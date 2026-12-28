import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import streamlit as st


st.set_page_config(
    page_title="JobTrack | Application dashboard",
    page_icon=":material/work:",
    layout="wide",
)

API_BASE_URL = os.getenv("JOBTRACKER_API_URL", "http://127.0.0.1:8000").rstrip("/")
STATUSES = ("Applied", "Interview", "Selected", "Rejected")


class ApiError(Exception):
    def __init__(self, message: str, status_code: int | None = None):
        super().__init__(message)
        self.status_code = status_code


def api_request(
    path: str,
    *,
    method: str = "GET",
    payload: dict | None = None,
    token: str | None = None,
    form_encoded: bool = False,
) -> dict | list | None:
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        if form_encoded:
            body = urlencode(payload).encode("utf-8")
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(
        f"{API_BASE_URL}{path}",
        data=body,
        headers=headers,
        method=method,
    )
    try:
        with urlopen(request, timeout=10) as response:
            response_body = response.read()
    except HTTPError as error:
        message = f"API request failed ({error.code})."
        try:
            error_body = json.loads(error.read().decode("utf-8"))
            detail = error_body.get("detail")
            if isinstance(detail, str):
                message = detail
            elif isinstance(detail, list):
                message = ", ".join(issue.get("msg", "Invalid value") for issue in detail)
        except (UnicodeDecodeError, json.JSONDecodeError):
            pass
        raise ApiError(message, error.code) from error
    except URLError as error:
        raise ApiError(
            f"Could not connect to the backend at {API_BASE_URL}: {error.reason}"
        ) from error

    if not response_body:
        return None
    try:
        return json.loads(response_body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ApiError("The backend returned an invalid JSON response.") from error


def sign_in(email: str, password: str) -> None:
    result = api_request(
        "/login",
        method="POST",
        payload={"username": email, "password": password},
        form_encoded=True,
    )
    if not isinstance(result, dict) or not result.get("access_token"):
        raise ApiError("The backend did not return an access token.")
    token = result["access_token"]
    profile = api_request("/users/me", token=token)
    if not isinstance(profile, dict):
        raise ApiError("The backend returned an invalid user profile.")
    st.session_state["token"] = token
    st.session_state["profile"] = profile


def render_authentication() -> None:
    st.title("Your next opportunity starts here.")
    st.write("Sign in or create an account to keep your applications organized.")
    sign_in_tab, register_tab = st.tabs(["Sign in", "Create account"])

    with sign_in_tab:
        with st.form("sign_in_form"):
            email = st.text_input("Email", type="email", autocomplete="email")
            password = st.text_input("Password", type="password", autocomplete="current-password")
            submitted = st.form_submit_button(
                "Sign in",
                type="primary",
                icon=":material/login:",
                width="stretch",
            )
        if submitted:
            try:
                sign_in(email.strip(), password)
                st.rerun()
            except ApiError as error:
                st.error(str(error))

    with register_tab:
        with st.form("register_form"):
            name = st.text_input("Name", autocomplete="name")
            email = st.text_input("Email address", type="email", autocomplete="email")
            password = st.text_input("Password", type="password", autocomplete="new-password")
            submitted = st.form_submit_button(
                "Create account",
                type="primary",
                icon=":material/person_add:",
                width="stretch",
            )
        if submitted:
            try:
                api_request(
                    "/register",
                    method="POST",
                    payload={"name": name.strip(), "email": email.strip(), "password": password},
                )
                sign_in(email.strip(), password)
                st.rerun()
            except ApiError as error:
                st.error(str(error))


def render_add_form(token: str) -> None:
    with st.expander("Add an application", icon=":material/add_circle:"):
        with st.form("add_application_form"):
            company_col, title_col = st.columns(2)
            company = company_col.text_input("Company", max_chars=100)
            title = title_col.text_input("Job title", max_chars=100)
            location_col, salary_col = st.columns(2)
            location = location_col.text_input("Location", max_chars=100)
            salary = salary_col.number_input("Annual salary (USD)", min_value=0, step=1000)
            status = st.selectbox("Status", STATUSES)
            submitted = st.form_submit_button(
                "Save application",
                type="primary",
                icon=":material/save:",
            )
        if submitted:
            try:
                api_request(
                    "/jobs",
                    method="POST",
                    token=token,
                    payload={
                        "company_name": company.strip(),
                        "job_title": title.strip(),
                        "location": location.strip(),
                        "salary": int(salary),
                        "status": status,
                    },
                )
                st.toast("Application added.", icon=":material/check_circle:")
                st.rerun()
            except ApiError as error:
                st.error(str(error))


def render_job_management(jobs: list[dict], token: str) -> None:
    if not jobs:
        return

    options = {f'{job["company_name"]} — {job["job_title"]} (#{job["id"]})': job for job in jobs}
    with st.expander("Edit or remove an application", icon=":material/edit_note:"):
        selected_label = st.selectbox("Select an application", list(options))
        job = options[selected_label]
        with st.form(f'edit_application_{job["id"]}'):
            company_col, title_col = st.columns(2)
            company = company_col.text_input(
                "Company",
                value=job["company_name"],
                max_chars=100,
            )
            title = title_col.text_input(
                "Job title",
                value=job["job_title"],
                max_chars=100,
            )
            location_col, salary_col = st.columns(2)
            location = location_col.text_input(
                "Location",
                value=job["location"],
                max_chars=100,
            )
            salary = salary_col.number_input(
                "Annual salary (USD)",
                min_value=0,
                value=max(0, int(job["salary"])),
                step=1000,
            )
            current_status = job.get("status", "Applied")
            status = st.selectbox(
                "Status",
                STATUSES,
                index=STATUSES.index(current_status) if current_status in STATUSES else 0,
            )
            submitted = st.form_submit_button(
                "Save changes",
                type="primary",
                icon=":material/save:",
            )
        if submitted:
            try:
                api_request(
                    f'/jobs/{job["id"]}',
                    method="PATCH",
                    token=token,
                    payload={
                        "company_name": company.strip(),
                        "job_title": title.strip(),
                        "location": location.strip(),
                        "salary": int(salary),
                        "status": status,
                    },
                )
                st.toast("Application updated.", icon=":material/check_circle:")
                st.rerun()
            except ApiError as error:
                st.error(str(error))

        st.write("")
        confirm_delete = st.checkbox(
            f'Permanently delete {job["company_name"]} — {job["job_title"]}',
            key=f'confirm_delete_{job["id"]}',
        )
        if st.button(
            "Delete application",
            disabled=not confirm_delete,
            icon=":material/delete:",
        ):
            try:
                api_request(f'/jobs/{job["id"]}', method="DELETE", token=token)
                st.toast("Application deleted.", icon=":material/check_circle:")
                st.rerun()
            except ApiError as error:
                st.error(str(error))


def render_dashboard(jobs: list[dict], token: str) -> None:
    st.title("Application tracker")
    st.caption("Keep every opportunity moving forward, one step at a time.")

    status_counts = {
        status: sum(1 for job in jobs if job.get("status") == status)
        for status in STATUSES
    }
    in_progress = status_counts["Applied"] + status_counts["Interview"]
    selected_rate = (status_counts["Selected"] / len(jobs) * 100) if jobs else 0

    with st.container(horizontal=True):
        st.metric("Total applications", len(jobs), border=True)
        st.metric("In progress", in_progress, border=True)
        st.metric("Interviews", status_counts["Interview"], border=True)
        st.metric("Selected", status_counts["Selected"], border=True)

    st.caption(f"Selection rate: {selected_rate:.1f}%")
    render_add_form(token)

    with st.container(horizontal=True):
        search = st.text_input(
            "Search applications",
            type="search",
            placeholder="Search companies, roles, or locations",
            icon=":material/search:",
        )
        selected_status = st.selectbox("Filter by status", ("All statuses", *STATUSES))

    filtered_jobs = [
        job
        for job in jobs
        if (selected_status == "All statuses" or job.get("status") == selected_status)
        and search.casefold()
        in " ".join(
            str(job.get(field, ""))
            for field in ("company_name", "job_title", "location")
        ).casefold()
    ]

    st.subheader("Your applications")
    st.caption(f"Showing {len(filtered_jobs)} of {len(jobs)} applications")
    if filtered_jobs:
        records = [
            {
                "Company": job.get("company_name", ""),
                "Job title": job.get("job_title", ""),
                "Location": job.get("location", ""),
                "Annual salary": job.get("salary", 0),
                "Status": job.get("status", ""),
            }
            for job in filtered_jobs
        ]
        st.dataframe(
            records,
            alt="Saved job applications with company, role, location, annual salary, and status.",
            column_config={
                "Annual salary": st.column_config.NumberColumn(
                    "Annual salary",
                    format="$%d",
                ),
                "Status": st.column_config.TextColumn("Status"),
            },
            hide_index=True,
        )
        render_job_management(jobs, token)
    elif jobs:
        st.info("No applications match those filters.", icon=":material/search_off:")
    else:
        st.info(
            "You haven't added any applications yet. Use **Add an application** to get started.",
            icon=":material/rocket_launch:",
        )


st.session_state.setdefault("token", None)
st.session_state.setdefault("profile", None)

with st.sidebar:
    st.title("JobTrack")
    st.caption("Your career, in one place.")
    st.caption(f"Backend: {API_BASE_URL}")
    if st.session_state["token"]:
        profile = st.session_state.get("profile") or {}
        st.success(f"Signed in as {profile.get('name', profile.get('email', 'user'))}")
        if st.button("Sign out", icon=":material/logout:", width="stretch"):
            st.session_state["token"] = None
            st.session_state["profile"] = None
            st.rerun()

if not st.session_state["token"]:
    render_authentication()
else:
    try:
        jobs_result = api_request("/jobs", token=st.session_state["token"])
        if not isinstance(jobs_result, list):
            raise ApiError("The backend returned an invalid applications list.")
        render_dashboard(
            jobs_result,
            st.session_state["token"],
        )
    except ApiError as error:
        if error.status_code == 401:
            st.session_state["token"] = None
            st.session_state["profile"] = None
            st.warning("Your session has expired. Please sign in again.")
            render_authentication()
        else:
            st.error(str(error))
            st.caption("Confirm that the FastAPI backend is running and the API URL is correct.")
            if st.button("Retry connection", icon=":material/refresh:"):
                st.rerun()
