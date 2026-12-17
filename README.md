# CodeSense AI — Stateful Code Review Agent

CodeSense AI is a stateful Pull Request code review agent powered by **Hindsight Agent Memory** and **Groq**. Instead of giving generic, stateless feedback on every PR, it remembers your engineering team's coding standards, architectural rules, and past review corrections—and actively applies them to future reviews.

## How Hindsight Memory Powers the Agent
* **Retain (`retain`):** Engineers teach the agent team-specific rules (e.g., *"Never use `print()` in production; always use `logging` and strict type hints"*), which are stored persistently in a Hindsight memory bank.
* **Recall (`recall`):** On every new PR, the agent queries Hindsight to retrieve relevant team standards before running the review.
* **Reflect (`reflect`):** Synthesizes recurring engineering conventions across the memory bank into a unified team standard summary.

## Tech Stack
* **Frontend & Backend:** Python + Streamlit
* **Memory Layer:** Hindsight Cloud (`hindsight-client`)
* **LLM Inference:** Groq API (`qwen/qwen3.8-27b` / auto-detected models)

## Local Setup

1. **Clone the repository**
   ```bash
   git clone <your-repo-url>
   cd code-review-agent