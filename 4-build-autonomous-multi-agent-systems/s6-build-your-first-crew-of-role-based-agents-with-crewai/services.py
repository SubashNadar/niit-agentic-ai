import os
from dotenv import load_dotenv

from crewai import Agent, Task, Crew, Process, LLM
from crewai_tools import SerperDevTool

load_dotenv()


def create_review_analysis_crew(product: str):
    """
    Create and execute a product review analysis crew for the given product.
    """

    # ------------------------------------------------------------------
    # Azure OpenAI configuration (STRICT)
    # ------------------------------------------------------------------
    api_key = os.getenv("AZURE_OPENAI_API_KEY")
    endpoint = os.getenv("AZURE_OPENAI_ENDPOINT")
    deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT_NAME")
    api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-02-15-preview")

    required = {
        "AZURE_OPENAI_API_KEY": api_key,
        "AZURE_OPENAI_ENDPOINT": endpoint,
        "AZURE_OPENAI_DEPLOYMENT_NAME": deployment,
        "AZURE_OPENAI_API_VERSION": api_version,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise ValueError(
            f"Missing required environment variables: {', '.join(missing)}"
        )

    llm = LLM(
        model=deployment,
        provider="azure_openai",
        azure_endpoint=endpoint,
        api_key=api_key,
        api_version=api_version,
        # Some deployments (e.g. reasoning models) only accept temperature=1
        temperature=float(os.getenv("AZURE_OPENAI_TEMPERATURE", "0.3")),
    )

    # ------------------------------------------------------------------
    # Initialize web search tool for review research
    # ------------------------------------------------------------------
    search_tool = SerperDevTool()

    # ------------------------------------------------------------------
    # Agents
    # ------------------------------------------------------------------
    review_researcher = Agent(
        role="Product Review Analyst",
        goal="Find and compile recent product reviews from multiple sources",
        backstory=(
            "You are a seasoned consumer research analyst who knows where authentic "
            "product reviews live - expert publications, retailer listings, forums and "
            "community discussions. You separate genuine user experiences from marketing "
            "fluff and always keep track of where each review came from."
        ),
        tools=[search_tool],
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )

    sentiment_analyzer = Agent(
        role="Customer Sentiment Specialist",
        goal="Analyze review sentiment and extract key themes",
        backstory=(
            "You are a customer experience specialist skilled at reading between the "
            "lines. You detect subtle praise, frustration and sarcasm, quantify overall "
            "sentiment, and group scattered feedback into clear, recurring themes."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )

    insights_reporter = Agent(
        role="Business Insights Writer",
        goal="Transform analysis into actionable business recommendations",
        backstory=(
            "You are a business strategist and writer who translates customer data into "
            "concise executive insights. Product managers and leadership rely on your "
            "reports to decide what to fix, what to promote and where to invest next."
        ),
        llm=llm,
        verbose=True,
        allow_delegation=False,
    )

    # ------------------------------------------------------------------
    # Tasks
    # ------------------------------------------------------------------
    research_task = Task(
        description=(
            "Search the web for recent customer and expert reviews of {product}. "
            "Find 3-5 detailed reviews from different sources that cover different "
            "aspects of the product such as quality, performance, usability, price/value "
            "and customer support. Capture the key points and ratings from each review."
        ),
        expected_output=(
            "A compilation of 3-5 reviews of {product}, each with a short summary of the "
            "reviewer's key points, any rating given, and the source reference (site name "
            "and URL)."
        ),
        agent=review_researcher,
        tools=[search_tool],
    )

    analyze_task = Task(
        description=(
            "Analyze the compiled reviews of {product}. Determine the overall sentiment "
            "and the sentiment of each review, identify the most praised features, the most "
            "common complaints, and any recurring themes across sources."
        ),
        expected_output=(
            "A structured sentiment analysis including: an overall sentiment score "
            "(e.g. positive/neutral/negative percentages or a 1-10 score), per-review "
            "sentiment, a categorized list of praised features, a categorized list of "
            "complaints, and the recurring themes with how often they appear."
        ),
        agent=sentiment_analyzer,
        context=[research_task],
    )

    report_task = Task(
        description=(
            "Using the sentiment analysis, write an executive summary report for {product}. "
            "Include a sentiment overview, key strengths, key weaknesses, and concrete "
            "recommendations for the business."
        ),
        expected_output=(
            "A professional executive report in markdown (300-400 words) with sections for "
            "Sentiment Overview, Key Strengths, Key Weaknesses, and Actionable "
            "Recommendations."
        ),
        agent=insights_reporter,
        context=[analyze_task],
        output_file="product_insights.md",
    )

    # ------------------------------------------------------------------
    # Crew
    # ------------------------------------------------------------------
    crew = Crew(
        agents=[review_researcher, sentiment_analyzer, insights_reporter],
        tasks=[research_task, analyze_task, report_task],
        process=Process.sequential,
        verbose=True,
        tracing=True,
    )

    return crew.kickoff(inputs={"product": product})
