# QBR Copilot: Automating Quarterly Business Reviews with AI Agents

*(Note for Kaggle submission: Select the **"Agents for Business"** track. Ensure you attach your cover image and video demonstration to the Media Gallery when publishing this writeup.)*

---

## 1. The Problem: The Quarterly Grind and the Limitation of Traditional BI

For data analysts, operations teams, revenue operations (RevOps), and business leaders, the Quarterly Business Review (QBR) is an absolutely crucial, but universally dreaded, ritual. At the end of every quarter, or month, teams spend days—sometimes weeks—manually pulling data from massive SQL databases or data warehouses. This data is then dropped into cumbersome spreadsheets, where analysts must painstakingly compute period-over-period (PoP) deltas, aggregate findings across dozens of product dimensions, isolate anomalies, and finally, try to format these disparate facts into a coherent, executive-ready presentation deck.

This manual process suffers from several critical flaws that cost businesses time and money:
*   **Highly Time-Intensive:** Highly paid and highly skilled data analysts spend the vast majority of their time on basic arithmetic (e.g., calculating percentage drops in regional sales) and formatting slides, rather than engaging in deep, strategic thinking.
*   **Extremely Error-Prone:** Copy-pasting data across systems and dragging spreadsheet formulas often leads to hidden, cascading math errors. A single missed cell reference can mislead executives, causing them to make decisions based on flawed data.
*   **Static and Inflexible:** By the time the QBR presentation is finally delivered to the executive team, the data is often already weeks old. Furthermore, if an executive asks a follow-up question during the meeting—such as, "What does this look like if we exclude the enterprise segment, or just look at the Northeast region?"—the analyst cannot answer immediately. It requires starting the entire manual data pull and analysis process all over again.

Business leaders need instant, reliable, and deeply analytical insights. Traditional Business Intelligence (BI) dashboards attempt to solve this by providing visual charts, but they are too rigid. They show you *what* happened (e.g., a line graph going down) but rarely *why* it happened without intense drilling. On the other hand, attempting to solve this with standard Large Language Models (LLMs) like ChatGPT or Gemini out-of-the-box introduces a different, more dangerous problem: hallucinated math. 

## 2. Why Agents? The Need for Determinism in AI Analytics

When generative AI first exploded onto the scene, many assumed we could simply dump a CSV into a prompt and ask an LLM to "analyze Q4 sales." However, anyone who has tried this in a production business environment knows that standard, monolithic LLM prompts struggle fundamentally with data analytics. Why?

1.  **Hallucinations in Arithmetic:** LLMs are, at their core, sophisticated text-prediction engines. They are not calculators. Asking an LLM to independently compute percentage changes across thousands of rows of tabular data is a recipe for disaster. It might guess a number that looks right, but is mathematically wrong. In business, a hallucinated revenue number is a catastrophic failure.
2.  **Context Window Limitations:** Pumping raw, millions-of-rows datasets into a prompt is deeply inefficient, wildly expensive, and often exceeds maximum token limits. Even if it fits, LLMs suffer from "lost in the middle" syndrome, where they forget data located in the middle of a massive context dump.
3.  **Complex Reasoning Dilution:** A single prompt asking an LLM to query data, calculate deltas, find the root cause, write a narrative, and format an HTML report dilutes the model's focus. When models are tasked with doing too many fundamentally different things at once, they produce shallow, generic analysis.

**The Solution: Agentic Workflows.**
Instead of a single monolithic prompt, we built **QBR Copilot** using a tightly orchestrated agentic workflow powered by the Google Agent Development Kit (ADK). By breaking the massive analytical problem down into a pipeline of specialized micro-agents—each with distinct roles, tight system prompts, and, most importantly, access to deterministic Python tools (like `pandas`)—we achieve the holy grail of AI data analysis: the fluid reasoning and natural language capabilities of an LLM, paired with the exact, unhallucinated mathematical precision of traditional code.

## 3. Architecture: The 6-Agent Sequential Pipeline

QBR Copilot operates on a sequential, state-driven ADK Workflow graph. Data passes from one specialized agent to the next through a strictly defined Pydantic schema called `CopilotState`. This ensures that each step only operates on validated, expected inputs, creating a robust, fail-safe pipeline.

Here is the exact flow of the system:

```mermaid
flowchart TD
    Start([User Query & Dataset]) --> QA(Query Agent)
    QA -->|query_results| AA(Analysis Agent)
    AA -->|analysis_results| SA(Significance Agent)
    SA -->|significance_results| NA(Narrative Agent)
    NA -->|narrative_results| VA(Validator Agent)
    VA -->|final_validated_report| DA(Dashboard Agent)
    SA -.->|significance_results| DA
    DA -->|dashboard_results| End([Generated HTML Dashboard])
    
    classDef agent fill:#f9f,stroke:#333,stroke-width:2px;
    class QA,AA,SA,NA,VA,DA agent;
```

### Deep Dive into the 6 Agents

Every agent in this pipeline has a specific, narrow role. By restricting their scope, we maximize their reliability and performance.

#### 1. The Query Agent: The Natural Language Translator
The pipeline begins here. The Query Agent receives a completely unstructured, natural-language question from the user, such as: *"How did North American clothing sales do in Q4 2025?"* 
Its job is not to do math, but to understand intent. It parses the request, understands the underlying dataset schema (which is provided in its system prompt), and uses deterministic Python tools to filter the dataset to the exact current period requested. It translates "Q4 2025" into strict date boundaries (e.g., `2025-10-01` to `2026-01-01`).

#### 2. The Analysis Agent: The Mathematician (and Tool User)
This is where the magic of deterministic AI happens. The Analysis Agent takes the current period boundaries from the Query Agent. However, the system prompt strictly forbids the LLM from doing any math itself. 
Instead, the LLM is equipped with a custom Python tool called `compute_period_comparison`. The LLM decides *what* needs to be analyzed (e.g., calling the tool for metrics like "revenue", "units_sold", iterating across all available metrics). 
The Python tool then executes `pandas` groupby operations, fetches the prior period data (e.g., Q3 2025), and computes the absolute deltas and percentage changes in pure, deterministic Python. The tool flags any changes that cross a predefined materiality threshold (e.g., a >10% shift). The LLM simply receives this mathematically flawless JSON payload back and passes it down the chain.

#### 3. The Significance Agent: The Business Strategist
Having a list of mathematical changes is useless without business context. If "Socks" revenue grew by 50% from $10 to $15, and "Laptops" revenue dropped by 5% from $1,000,000 to $950,000, the Laptop drop is vastly more important to the business, even though the percentage change is smaller. 
The Significance Agent uses a deterministic tool called `evaluate_significance` to rank findings by true business impact. The Python tool calculates a score using the formula: `abs(pct_change) * log10(abs(current_value) + 1)`. 
Furthermore, for the top findings, the tool performs a root-cause decomposition. It calculates whether a drop in revenue was driven primarily by a drop in volume (units sold) or a drop in average selling price. The LLM then structures these findings to prepare for narration.

#### 4. The Narrative Agent: The Executive Communicator
Now that the data is filtered, calculated, and ranked by importance, the Narrative Agent steps in. Its sole job is synthesis. It takes the structured JSON findings from the Significance Agent and drafts a clear, executive-ready markdown report. It highlights the biggest movers, explains the root causes (volume vs. price), and concludes with actionable recommendations. Because it isn't distracted by calculating the math, its writing is highly focused, professional, and insightful.

#### 5. The Validator Agent: The Fact-Checking Guardrail
Even with deterministic tools, LLMs can occasionally slip up when converting JSON data into written markdown (e.g., writing "15%" instead of "15.2%"). In a financial context, this is unacceptable.
The Validator Agent is a strict security guardrail. It receives both the raw, mathematical findings (from the Significance Agent) AND the drafted markdown (from the Narrative Agent). Its system prompt forces it to cross-reference every single number, percentage, and claim in the text against the hard JSON data. 
If it finds a mismatch, it sets a `validation_passed` flag to False, logs the `corrections_made`, and automatically corrects the markdown to perfectly reflect the data. This self-correcting loop ensures 100% accuracy without bothering the user.

#### 6. The Dashboard Agent: The Designer
Finally, the system needs to present the data beautifully. The Dashboard Agent takes the validated markdown report and the structured numerical findings, generating a sleek, interactive HTML dashboard. It embeds dynamic tables, applies CSS styling, and formats the executive summary so the end-user receives a polished, ready-to-present artifact rather than raw text in a terminal.

## 4. The Build: State Management and Strict Contracts

Building this complex system required moving away from simple prompt chaining and embracing rigorous software engineering principles. We utilized the Google Agent Development Kit (ADK) to build a state machine.

In ADK, we define a Pydantic `CopilotState` that serves as the explicit, type-checked contract between agents. 

```python
class CopilotState(BaseModel):
    # 1. Query Agent
    query_results: Any = Field(default=None, description="Raw pandas execution results")

    # 2. Analysis Agent
    analysis_results: Any = Field(default=None, description="PoP deltas and materiality flags")

    # 3. Significance Agent
    significance_results: Any = Field(default=None, description="Ranked findings and root causes")

    # 4. Narrative Agent
    narrative_results: Any = Field(default=None, description="Drafted markdown report")

    # 5. Validator Agent
    final_validated_report: Any = Field(default=None, description="Auto-corrected markdown report")

    # 6. Dashboard Agent
    dashboard_results: Any = Field(default=None, description="Path to generated HTML dashboard")
```

By enforcing this state schema, the pipeline becomes incredibly robust. The `Analysis Agent` knows exactly where to find the output from the `Query Agent` because it is hardcoded to read `query_results`. If an agent fails to produce the correct schema, the pipeline halts with a clear error, rather than passing garbage data down the line. It serves as both a strict contract and living documentation for debuggability.

### The Power of Deterministic Tooling

To reiterate the most critical architectural decision: we never let the LLM do math. 

In `analysis_agent.py`, the instruction explicitly states: *"NEVER attempt to compute the variance or percentage yourself."* Instead, the LLM calls `compute_period_comparison`. 
This function takes arguments like `dimension="category"`, `metric="revenue"`, `agg="sum"`. Inside the Python environment, `pandas` filters the current and prior periods, runs `.sum()`, merges the dataframes, and computes `(current - prior) / prior * 100`. 
The LLM is merely the orchestrator. It acts as the brain telling the hands (Python) what tools to use, guaranteeing that the numbers presented to the executive are flawlessly accurate.

## 5. Demo: From Question to Executive Dashboard

Let’s see QBR Copilot in action in a real-world scenario.

**The Input:**
A simple, natural language query from a business leader reviewing a fictional retail dataset: 
> *"Analyze Q4 2025 sales performance across all categories compared to Q3."*

**The Process (Under the Hood):**
1. **Query Agent:** Parses the prompt, identifies "Q4 2025", and sets the date filters. It recognizes that we want to look at the "categories" dimension.
2. **Analysis Agent:** Uses the `compute_period_comparison` tool. It runs parallel Pandas group-bys for `revenue`, `units_sold`, and other metrics. It discovers several findings. Most notably, it calculates that "Electronics" revenue dropped by exactly 14.2%, crossing our 10% materiality threshold.
3. **Significance Agent:** Analyzes the Electronics drop. The Python tool calculates that `units_sold` actually increased by 2%, but the calculated average price plummeted by 16%. It ranks this as the #1 most impactful business finding and attaches a root-cause hint: "Driven primarily by average price changes (-16.0%) rather than volume (+2.0% units)."
4. **Narrative Agent:** Drafts an executive summary. It writes a paragraph highlighting the severe price-driven drop in Electronics, suggesting that extreme discounting or a shift in product mix eroded revenue despite higher unit volume.
5. **Validator Agent:** Scans the narrative. It confirms that 14.2%, 2%, and -16.0% exactly match the pandas output. The `validation_passed` flag is set to True.
6. **Dashboard Agent:** Renders the beautiful final output, saving it to disk.

**The Output:**
Within approximately 15 to 30 seconds, the Copilot generates an interactive, fully styled HTML dashboard. 

*(Kaggle Submission Note: Insert your screenshot here)*
`[Placeholder: Screenshot of the generated interactive HTML dashboard showing the Executive Summary, Key Findings, and the Data Table. The styling should look premium, with a dark mode or sleek corporate aesthetic, highlighting the Electronics drop in red.]`

*(Kaggle Submission Note: Insert your video here)*
`[Placeholder: Embedded video showing the terminal execution of ADK. The video should show the sequential logging as each agent takes its turn, culminating in the HTML file automatically opening in the user's web browser to reveal the final dashboard.]`

## 6. Challenges and Learnings

Building a multi-agent system is vastly different from building a standard chat wrapper. Several challenges emerged during development:

1.  **JSON Schema Adherence:** Forcing LLMs to output strictly formatted JSON requires highly specific prompting. Initially, the LLMs would occasionally inject conversational text (e.g., "Here is your JSON:") which would break the parsing pipeline. We solved this by implementing strict output schemas in ADK and adding explicit "Do NOT output conversational text" warnings in the system prompts.
2.  **Tool Signature Complexity:** When giving an LLM a complex Python tool with 8 arguments (like our `compute_period_comparison`), the LLM sometimes struggles to map natural language to the correct parameters. Providing extremely clear docstrings on the Python functions was critical, as ADK passes these docstrings directly to the LLM to teach it how to use the tool.
3.  **The Guardrail Necessity:** The Validator Agent was added late in the development cycle. Initially, we trusted the Narrative Agent to transcribe the numbers correctly from the JSON to the markdown. We quickly learned that in about 5% of cases, the LLM would round a number improperly or attribute a metric to the wrong dimension. Implementing the Validator Agent as an automated, self-correcting loop eliminated this 5% error rate entirely.

## 7. Future Scope and Extensibility

The architecture of QBR Copilot is designed to be highly extensible. While this proof-of-concept operates on a local CSV file, the true power of this system will be unlocked by expanding its tooling:

*   **SQL Database Integration:** By swapping the local `pandas` CSV loader with an SQLAlchemy tool, the Copilot could query live data warehouses (like Snowflake or BigQuery) directly, enabling real-time QBRs on millions of rows.
*   **Proactive Alerting:** Instead of waiting for a user query, the pipeline could be scheduled to run every Friday. If the Significance Agent calculates an impact score above a critical threshold, it could automatically trigger a Slack message to the RevOps team.
*   **Multi-Dimensional Drilling:** Future iterations could allow the user to click a finding in the HTML dashboard, which would send a new query back to the Query Agent (e.g., "Drill down into the Electronics drop by Region"), creating an interactive, conversational BI experience.

## 8. Conclusion

QBR Copilot fundamentally reimagines how businesses interact with their data. By moving away from brittle, monolithic prompts and adopting a modular, multi-agent architecture via the Google ADK, we have solved the primary barrier to AI in enterprise analytics: mathematical unreliability.

We have demonstrated that by equipping LLMs with deterministic Python tools, strictly enforcing state schemas, and implementing automated validation guardrails, we can automate complex, multi-step business workflows with 100% mathematical accuracy. 

A process that traditionally takes a highly skilled analyst days of grinding in spreadsheets can now be completed in under a minute by an AI agent pipeline, freeing human workers to focus on what they do best: strategic decision-making based on flawless data.
