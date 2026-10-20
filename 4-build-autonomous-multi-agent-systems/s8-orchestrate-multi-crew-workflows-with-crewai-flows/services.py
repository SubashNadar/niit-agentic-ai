import os
import re
import asyncio
from typing import Literal
from crewai.flow.flow import Flow, start, listen, router
from crewai import Agent, Task, Crew
from crewai.llms.providers.azure.completion import AzureCompletion
from dotenv import load_dotenv
from models import ResumeFlowState

load_dotenv()

Track = Literal["data_analyst_track", "hr_track", "sales_track", "general_track"]

# Keywords used by classify_resume to score each track.
TRACK_KEYWORDS: dict[str, tuple[str, list[str]]] = {
    "data_analyst_track": ("Data Analyst", ["sql", "python", "tableau", "power bi", "pandas", "analytics", "machine learning", "data"]),
    "hr_track": ("HR Manager", ["recruitment", "recruiting", "hr", "human resources", "onboarding", "compliance", "payroll", "talent"]),
    "sales_track": ("Sales Executive", ["sales", "quota", "crm", "salesforce", "pipeline", "account executive", "revenue"]),
}


class _AzureChatLLM(AzureCompletion):
    """
    Azure OpenAI chat client that never sends stop sequences.

    CrewAI adds stop words for ReAct-style agents, but this deployment rejects the
    `stop` parameter (unsupported_parameter), so it is disabled here.
    """

    def supports_stop_words(self) -> bool:
        return False


def _build_azure_llm() -> "AzureCompletion":
    """
    Build and return a configured Azure OpenAI LLM instance.
    """
    api_key = os.getenv("AZURE_OPENAI_API_KEY", "")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME", "")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-08-01-preview")

    missing = [
        name for name, value in (
            ("AZURE_OPENAI_API_KEY", api_key),
            ("AZURE_OPENAI_ENDPOINT", endpoint),
            ("AZURE_OPENAI_DEPLOYMENT_NAME", deployment),
        ) if not value.strip()
    ]
    if missing:
        raise ValueError(f"Missing required Azure OpenAI settings: {', '.join(missing)}")

    return _AzureChatLLM(
        model=deployment,
        api_key=api_key,
        endpoint=endpoint,
        api_version=api_version,
    )


class ResumeScreeningFlow(Flow[ResumeFlowState]):

    def __init__(self):
        super().__init__()
        self.llm = _build_azure_llm()

    @start()
    def classify_resume(self) -> Track:
        """
        Entry point: Classify the role based on resume content.
        """
        text = self.state.resume_text.lower()

        best_track: Track = "general_track"
        best_hits = 0
        for track, (role_label, keywords) in TRACK_KEYWORDS.items():
            hits = sum(1 for kw in keywords if re.search(rf"\b{re.escape(kw)}\b", text))
            if hits > best_hits:
                best_track, best_hits = track, hits

        self.state.classified_role = TRACK_KEYWORDS[best_track][0] if best_hits else "General"
        return best_track

    @router(classify_resume)
    def route_application(self, track: str) -> Track:
        """
        Route to appropriate evaluator crew.
        """
        valid_tracks = ("data_analyst_track", "hr_track", "sales_track", "general_track")
        return track if track in valid_tracks else "general_track"

    def _run_evaluator(self, role_name: str, goal: str, criteria: str, evaluator_type: str) -> str:
        """
        Helper to run a specialized evaluator crew.
        """
        agent = Agent(
            role=role_name,
            goal=goal,
            backstory=f"You are a {role_name} reviewing candidates for {self.state.applying_for}.",
            llm=self.llm,
            verbose=False,
        )

        task = Task(
            description=(
                f"Evaluate the resume of {self.state.candidate_name} for the position "
                f"'{self.state.applying_for}' ({evaluator_type} track). "
                f"Assess the candidate against these criteria: {criteria}.\n\n"
                f"Resume:\n{self.state.resume_text}"
            ),
            expected_output=(
                "A detailed written justification covering strengths, gaps, and a hiring "
                "recommendation. Plain text only, no JSON."
            ),
            agent=agent,
        )

        crew = Crew(agents=[agent], tasks=[task], verbose=False)
        result = crew.kickoff()

        self.state.evaluator_role = role_name
        self.state.justification = result.raw
        return result.raw

    @listen("data_analyst_track")
    def run_data_analyst_crew(self) -> str:
        """
        Listener for Data Analyst track.
        """
        return self._run_evaluator(
            role_name="Lead Data Scientist",
            goal="Assess whether the candidate has the technical depth for data analysis roles.",
            criteria="SQL, Python, Tableau, statistics, and experience turning data into business insight",
            evaluator_type="data_analyst",
        )

    @listen("hr_track")
    def run_hr_crew(self) -> str:
        """
        Listener for HR track.
        """
        return self._run_evaluator(
            role_name="HR Director",
            goal="Assess the candidate's fit for people operations and HR roles.",
            criteria="Recruitment, compliance, employee relations, and HR systems experience",
            evaluator_type="hr",
        )

    @listen("sales_track")
    def run_sales_crew(self) -> str:
        """
        Listener for Sales track.
        """
        return self._run_evaluator(
            role_name="VP of Sales",
            goal="Assess the candidate's ability to generate and manage revenue.",
            criteria="Quota attainment, pipeline management, CRM proficiency, and deal closing track record",
            evaluator_type="sales",
        )

    @listen("general_track")
    def run_general_crew(self) -> str:
        """
        Listener for General track.
        """
        return self._run_evaluator(
            role_name="General Recruiter",
            goal="Assess the candidate's overall employability for the position.",
            criteria="Employability, relevant experience, communication, and overall role alignment",
            evaluator_type="general",
        )


async def process_resume(candidate_name: str, resume_text: str, applying_for: str):
    """
    Process a resume through the multi-crew flow.

    Returns the flow instance (holding the final state) and the flow's final result.
    """
    flow = ResumeScreeningFlow()
    flow.state.candidate_name = candidate_name
    flow.state.resume_text = resume_text
    flow.state.applying_for = applying_for

    loop = asyncio.get_running_loop()
    result = await loop.run_in_executor(None, flow.kickoff)
    return flow, result
