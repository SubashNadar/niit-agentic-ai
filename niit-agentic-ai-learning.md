# What I learned: NIIT Building Agentic AI Systems

A summary of the NIIT StackRoute **Building Agentic AI Systems** programme (2026), course by course, with the
projects in this repository that show each skill. Four courses, from Python foundations to autonomous multi-agent
systems, each ending in a capstone and a presentation.

## 1 · Python essentials for building AI agents

[`1-python-essentials-for-building-ai-agents/`](1-python-essentials-for-building-ai-agents)

- **Python foundations:** functions, modules, packages and data handling, practised through small exercises
  (calculator, BMI interpreter, vowel checker, reverse digits) and modular apps (sales analyzer, student management,
  product catalog with a discount engine, movie collection).
- **Calling LLMs from code:** cloud models (Gemini) with a local fallback (Ollama), built up step by step as the
  *Study Buddy* AI tutor.
- **Service design:** the tutor as a FastAPI REST API, tested with pytest, split into gRPC microservices, and backed
  by PostgreSQL; also built with GitHub Copilot.
- **Capstone:** *Code Mentor*, an AI pair programmer that explains, debugs and reviews code with a model fallback
  chain ([code-mentor](https://github.com/SubashNadar/code-mentor)).

## 2 · Deploying intelligent conversational agents

[`2-deploy-intelligent-conversational-agents/`](2-deploy-intelligent-conversational-agents)

- **LangChain basics:** prompt templates, chains and structured output, all on one *Travel & Trip Planner* agent
  that grew across the sprints.
- **Agent abilities:** tool calling, routing questions to the right chain, and conversation memory.
- **Making it a product:** a React frontend on a FastAPI backend, Auth0 login and permissions, and Langfuse +
  OpenTelemetry tracing.
- **Other platforms:** no-code agents in Langflow with an Astra DB knowledge base; an Azure AI Foundry chat with
  document analysis and function calling.
- **Capstone:** a personal finance budget advisor agent
  ([finance-budget-advisor-agent](https://github.com/SubashNadar/finance-budget-advisor-agent)).

## 3 · RAG (retrieval-augmented generation) systems

[`3-build-rag-based-systems/`](3-build-rag-based-systems)

- **Infrastructure:** Postgres with pgvector as the vector store.
- **Ingestion:** loading documents, chunking, embedding and storing them, with LangChain.
- **Retrieval:** semantic search, then answers grounded in the retrieved text.
- **Advanced documents:** LlamaIndex processing, and LlamaParse for tables and images.
- **Better retrieval:** fusion retrieval (several searches merged) plus guardrails on what goes in and out.
- **Agentic RAG:** the agent decides whether to query structured data with SQL or search documents.
- **Integration:** connecting outside systems through MCP (Model Context Protocol).
- **Quality:** evaluating a RAG pipeline against SLOs (faithfulness, relevance, latency), and handing over to a
  human with the conversation context.
- **Capstone:** *ResearchHub*, a RAG chatbot over uploaded research documents.

## 4 · Autonomous multi-agent systems

[`4-build-autonomous-multi-agent-systems/`](4-build-autonomous-multi-agent-systems)

- **LangGraph:** stateful agents; multi-agent workflows designed as state machines (loan assessment); ReAct agents
  that reason and act with tools (banking support); plan-act-check loops (market research); self-correcting agents
  that critique and retry (documentation writer).
- **CrewAI:** role-based crews (product review analysis), a manager agent delegating to workers (expense policy),
  and multi-crew flows (resume screening and routing).
- **Production concerns:** cutting cost and latency while keeping quality, by routing each request to the right
  model with LiteLLM.
- **Capstone:** *Event Pilot*, an autonomous event-planning team with specialist agents, manager review and a
  reflection retry ([event-pilot](https://github.com/SubashNadar/event-pilot)).

## Patterns that run through everything

- **Ground the model:** answer from retrieved sources and cite them.
- **Agents as graphs:** each step does one job; a router picks the path; a critic checks the output; a human
  approves when it matters.
- **Safety:** guardrails before and after the model, and safe fallbacks when the model or the data is unavailable.
- **Measure, don't guess:** SLOs, evaluation sets, LLM-as-judge and tracing in Langfuse.
- **Ship it:** APIs, authentication, a frontend and deployment, not just notebooks.

## Final capstone: Nya-AI

**[Nya-AI](https://nya-ai-web.vercel.app)** brings most of this together in one live app: cited answers from Indian
criminal law (BNS, BNSS, BSA, IPC) using LlamaIndex + pgvector hybrid retrieval, a LangGraph graph with a citation
critic and advocate review, an MCP server, guardrails, 16 tracked SLOs (Ragas, LLM judge, Langfuse), and Auth0,
Razorpay, Vercel and Neon in production. Its code is in a separate private repository.

## Tools used across the programme

| Area | Tools |
|---|---|
| Languages and APIs | Python, FastAPI, gRPC, pytest, uv |
| LLMs | Azure OpenAI, Gemini, Ollama, LiteLLM |
| Frameworks | LangChain, LlamaIndex, LlamaParse, LangGraph, CrewAI, Langflow |
| Data | PostgreSQL, pgvector, Astra DB |
| Integration | MCP |
| Observability and evaluation | Langfuse, OpenTelemetry, SLO evaluation, LLM-as-judge |
| Product | React, Auth0, Azure AI Foundry, Docker |
