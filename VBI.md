For your Armstrong Environment Monitoring FYP, the technologies and methodology involved in the **Virtual Business Intelligence (VBI) and Data Warehouse** can be divided into two main areas:

1. **Technologies** — the software, frameworks, libraries, databases, and AI models used to develop the system.
2. **Methodologies** — the systematic approaches used to design the warehouse, process data, train/refine the AI, perform analytics, and evaluate the results.

I'll distinguish the recommended technologies from the methodologies so that you can use this structure for your FYP technical documentation.

# **1. Technologies involved**

## **A. Data Warehouse technology stack**

Recommended stack

| Technology             | Category                          | Technical purpose                                              |
| ---------------------- | --------------------------------- | -------------------------------------------------------------- |
| PostgreSQL             | Relational Database               | Store operational data and analytical warehouse data           |
| Python                 | Programming Language              | Implement ETL and data processing                              |
| Pandas                 | Data Processing Library           | Clean, transform, reshape, and analyze data                    |
| SQLAlchemy             | Database Integration              | Connect Python ETL and analytics services to PostgreSQL        |
| SQL                    | Query Language                    | Perform aggregations, filtering, joins, and analytical queries |
| Alembic                | Database Migration                | Manage database schema changes                                 |
| dbt Core               | Data Transformation (optional)    | Manage SQL-based transformations and data quality tests        |
| Windows Task Scheduler | ETL Scheduling                    | Schedule periodic ETL jobs for the initial prototype           |
| Apache Airflow         | Workflow Orchestration (optional) | Manage complex, dependent ETL workflows                        |

## **B. Virtual Business Intelligence technology stack**

| Technology                           | Category                             | Technical purpose                                                        |
| ------------------------------------ | ------------------------------------ | ------------------------------------------------------------------------ |
| Large Language Model (LLM) API       | AI / NLP                             | Understand natural-language business questions and generate explanations |
| FastAPI                              | Backend Framework                    | Expose VBI API endpoints                                                 |
| Python                               | Programming Language                 | Orchestrate the VBI processing pipeline                                  |
| Pydantic                             | Data Validation                      | Validate AI-generated query plans and response structures                |
| SQL                                  | Analytics Query Language             | Retrieve and calculate warehouse results                                 |
| Pandas                               | Analytics Library                    | Perform statistical calculations and data analysis                       |
| React TypeScript                     | Frontend                             | Build conversational BI and analytical interfaces                        |
| Recharts                             | Data Visualization                   | Render dynamic charts and graphs                                         |
| PostgreSQL + pgvector                | Vector Database Extension (optional) | Store embeddings for document retrieval in RAG                           |
| LangGraph (optional)                 | AI Workflow Orchestration            | Manage multi-step AI workflows and conversation state                    |
| Hugging Face Transformers (optional) | AI Training                          | Support local model fine-tuning                                          |
| PEFT / LoRA (optional)               | Model Fine-tuning                    | Efficiently fine-tune supported models                                   |
| PyTorch (optional)                   | Deep Learning Framework              | Train and fine-tune models                                               |
| pytest                               | Testing Framework                    | Test ETL, analytics, VBI outputs, and security                           |

# **2. Methodologies involved**

## **A. Data Warehouse methodologies**

**1. Kimball Dimensional Modeling**

Use a Star Schema consisting of fact and dimension tables to organize environmental monitoring data for business analytics.

**2. ETL (Extract, Transform, Load)**

Extract raw IoT data, clean and standardize measurements, resolve dimension keys, remove duplicates, and load the data into the warehouse.

**3. Data Quality Management**

Apply schema validation, missing-value checks, range validation, duplicate detection, timestamp validation, and consistency checks.

**4. Historical Data Management**

Store timestamped readings and preserve historical changes in relevant dimensions, such as device location, when required.

## **B. Virtual Business Intelligence methodologies**

**1. Natural Language Processing (NLP)**

Interpret user questions, identify analytical intent, recognize metrics, and extract filters, grouping, and time ranges.

**2. Controlled Natural Language-to-SQL (NL2SQL)**

Convert natural-language questions into structured query plans, validate them, and generate approved SQL queries.

**3. Prompt Engineering**

Provide domain definitions, supported metrics, output requirements, examples, and behavioral constraints to the LLM.

**4. Retrieval-Augmented Generation (RAG)**

Retrieve relevant documents, such as manuals and approved monitoring policies, to ground responses in external knowledge.

**5. Supervised Fine-Tuning (SFT) — Optional**

Train a supported model on labeled questions and query plans to improve domain-specific intent recognition and structured output generation.

**6. Statistical Analytics**

Use aggregation, trend analysis, ranking, statistical anomaly detection, and historical comparison to produce numerical insights.

## **C. AI evaluation methodology**

You need a structured evaluation process to determine whether the VBI is reliable.

| Method                           | Evaluation purpose                                            |
| -------------------------------- | ------------------------------------------------------------- |
| Train-validation-test split      | Evaluate model generalization when fine-tuning                |
| Intent classification evaluation | Measure intent accuracy and Macro F1                          |
| Query-plan validation            | Check whether generated plans match expected plans            |
| Numerical result comparison      | Compare VBI calculations with reference SQL results           |
| Groundedness evaluation          | Check whether AI explanations are supported by retrieved data |
| Human evaluation                 | Assess usefulness, relevance, clarity, and recommendations    |
| RBAC testing                     | Verify that users cannot access unauthorized data             |
| Regression testing               | Ensure changes do not break previously working queries        |

# **3. The complete methodology flow**

This is the end-to-end methodology I recommend for your FYP.

\#chatgpt-mermaid-\_r_2hh\_{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;fill:rgb(237, 237, 237);}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#chatgpt-mermaid-\_r_2hh\_ .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2hh\_ .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#chatgpt-mermaid-\_r_2hh\_ .error-icon{fill:rgb(48, 48, 48);}#chatgpt-mermaid-\_r_2hh\_ .error-text{fill:rgb(237, 237, 237);stroke:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ .edge-thickness-normal{stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .edge-thickness-thick{stroke-width:3.5px;}#chatgpt-mermaid-\_r_2hh\_ .edge-pattern-solid{stroke-dasharray:0;}#chatgpt-mermaid-\_r_2hh\_ .edge-thickness-invisible{stroke-width:0;fill:none;}#chatgpt-mermaid-\_r_2hh\_ .edge-pattern-dashed{stroke-dasharray:3;}#chatgpt-mermaid-\_r_2hh\_ .edge-pattern-dotted{stroke-dasharray:2;}#chatgpt-mermaid-\_r_2hh\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_2hh\_ .marker.cross{stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_2hh\_ svg{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:16px;}#chatgpt-mermaid-\_r_2hh\_ p{margin:0;}#chatgpt-mermaid-\_r_2hh\_ .label{font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ .cluster-label text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ .cluster-label span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ .cluster-label span p{background-color:transparent;}#chatgpt-mermaid-\_r_2hh\_ .label text,#chatgpt-mermaid-\_r_2hh\_ span{fill:rgb(237, 237, 237);color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ .node rect,#chatgpt-mermaid-\_r_2hh\_ .node circle,#chatgpt-mermaid-\_r_2hh\_ .node ellipse,#chatgpt-mermaid-\_r_2hh\_ .node polygon,#chatgpt-mermaid-\_r_2hh\_ .node path{fill:rgb(17, 40, 19);stroke:rgb(58, 132, 63);stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .rough-node .label text,#chatgpt-mermaid-\_r_2hh\_ .node .label text,#chatgpt-mermaid-\_r_2hh\_ .image-shape .label,#chatgpt-mermaid-\_r_2hh\_ .icon-shape .label{text-anchor:middle;}#chatgpt-mermaid-\_r_2hh\_ .node .katex path{fill:#000;stroke:#000;stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .rough-node .label,#chatgpt-mermaid-\_r_2hh\_ .node .label,#chatgpt-mermaid-\_r_2hh\_ .image-shape .label,#chatgpt-mermaid-\_r_2hh\_ .icon-shape .label{text-align:center;}#chatgpt-mermaid-\_r_2hh\_ .node.clickable{cursor:pointer;}#chatgpt-mermaid-\_r_2hh\_ .root .anchor path{fill:rgb(175, 175, 175)!important;stroke-width:0;stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_2hh\_ .arrowheadPath{fill:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_2hh\_ .edgePath .path{stroke:rgb(175, 175, 175);stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .flowchart-link{stroke:rgb(175, 175, 175);fill:none;}#chatgpt-mermaid-\_r_2hh\_ .edgeLabel{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_2hh\_ .edgeLabel p{background-color:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_2hh\_ .edgeLabel rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_2hh\_ .labelBkg{background-color:rgba(0, 0, 0, 0.5);}#chatgpt-mermaid-\_r_2hh\_ .cluster rect{fill:rgb(48, 48, 48);stroke:rgba(255, 255, 255, 0.15);stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .cluster text{fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ .cluster span{color:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ div.mermaidTooltip{position:absolute;text-align:center;max-width:200px;padding:2px;font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";font-size:12px;background:rgb(48, 48, 48);border:1px solid rgba(255, 255, 255, 0.15);border-radius:2px;pointer-events:none;z-index:100;}#chatgpt-mermaid-\_r_2hh\_ .flowchartTitleText{text-anchor:middle;font-size:18px;fill:rgb(237, 237, 237);}#chatgpt-mermaid-\_r_2hh\_ rect.text{fill:none;stroke-width:0;}#chatgpt-mermaid-\_r_2hh\_ .icon-shape,#chatgpt-mermaid-\_r_2hh\_ .image-shape{background-color:rgb(0, 0, 0);text-align:center;}#chatgpt-mermaid-\_r_2hh\_ .icon-shape p,#chatgpt-mermaid-\_r_2hh\_ .image-shape p{background-color:rgb(0, 0, 0);padding:2px;}#chatgpt-mermaid-\_r_2hh\_ .icon-shape .label rect,#chatgpt-mermaid-\_r_2hh\_ .image-shape .label rect{opacity:0.5;background-color:rgb(0, 0, 0);fill:rgb(0, 0, 0);}#chatgpt-mermaid-\_r_2hh\_ .label-icon{display:inline-block;height:1em;overflow:visible;vertical-align:-0.125em;}#chatgpt-mermaid-\_r_2hh\_ .node .label-icon path{fill:currentColor;stroke:revert;stroke-width:revert;}#chatgpt-mermaid-\_r_2hh\_ .node .neo-node{stroke:rgb(58, 132, 63);}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node rect,#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].cluster rect,#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node polygon{stroke:url(#chatgpt-mermaid-\_r_2hh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].swimlane.cluster rect{filter:none;}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node path{stroke:url(#chatgpt-mermaid-\_r_2hh\_-gradient);stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node .outer-path{filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node .neo-line path{stroke:rgb(58, 132, 63);filter:none;}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node circle{stroke:url(#chatgpt-mermaid-\_r_2hh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].node circle .state-start{fill:#000000;}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].icon-shape .icon{fill:url(#chatgpt-mermaid-\_r_2hh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2hh\_ [data-look="neo"].icon-shape .icon-neo path{stroke:url(#chatgpt-mermaid-\_r_2hh\_-gradient);filter:drop-shadow( 1px 2px 2px rgba(185,185,185,1));}#chatgpt-mermaid-\_r_2hh\_ .node text{font-size:14px;font-weight:600;letter-spacing:normal;fill:rgb(140, 223, 173);}#chatgpt-mermaid-\_r_2hh\_ .edgeLabels text{font-size:13px;font-weight:600;letter-spacing:-0.08px;fill:rgb(140, 223, 173);}#chatgpt-mermaid-\_r_2hh\_ .node tspan[font-weight="normal"],#chatgpt-mermaid-\_r_2hh\_ .edgeLabels tspan[font-weight="normal"]{font-weight:600;}#chatgpt-mermaid-\_r_2hh\_ .edgeLabel .label rect{opacity:1;rx:13px;ry:13px;fill:rgb(2, 28, 12);stroke:rgb(26, 75, 45);stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .node rect,#chatgpt-mermaid-\_r_2hh\_ .node circle,#chatgpt-mermaid-\_r_2hh\_ .node ellipse,#chatgpt-mermaid-\_r_2hh\_ .node polygon,#chatgpt-mermaid-\_r_2hh\_ .node path{fill:rgb(0, 55, 22);stroke:rgba(255, 255, 255, 0.1);stroke-width:1px;}#chatgpt-mermaid-\_r_2hh\_ .node rect{rx:16px;ry:16px;}#chatgpt-mermaid-\_r_2hh\_ .mermaid-decision .label-container{fill:rgb(2, 28, 12);stroke:rgb(26, 75, 45);stroke-dasharray:2,2;}#chatgpt-mermaid-\_r_2hh\_ .edgePaths .flowchart-link{stroke:rgb(175, 175, 175);stroke-width:1px;stroke-linecap:round;stroke-linejoin:round;}#chatgpt-mermaid-\_r_2hh\_ .marker{fill:rgb(175, 175, 175);stroke:rgb(175, 175, 175);}#chatgpt-mermaid-\_r_2hh\_ :root{--mermaid-font-family:-apple-system-body,ui-sans-serif,-apple-system,system-ui,"Segoe UI",Helvetica,"Apple Color Emoji",Arial,sans-serif,"Segoe UI Emoji","Segoe UI Symbol";}IoT Environmental DataCollectionOperational PostgreSQLETL: Extract, Transform, LoadData Quality ValidationKimball Star Schema DataWarehouseSQL / Python AnalyticsUser Business QuestionNLP Intent RecognitionLLM Structured Query PlanSemantic Layer MappingRBAC and Query ValidationVerified Analytical ResultsLLM Insight GenerationMonitoring Manuals / PoliciesRAG Document RetrievalResponse ValidationBusiness InsightsCharts and DashboardsSuggested ActionsEvaluation DatasetAI and Analytics Evaluation

# **4. AI training methodology — refined recommendation**

For your VBI, I recommend using a progressive AI development methodology.

1. **Stage 1: Baseline LLM**

   Use an existing LLM API with carefully designed prompts. No fine-tuning initially.
2. **Stage 2: Structured Query Planning**

   Add Pydantic-validated query plans and a semantic layer so questions map to approved analytical operations.
3. **Stage 3: Tool Calling**

   Allow the LLM to invoke controlled analytics functions, such as `get_humidity_trend()` or `compare_branches()`.
4. **Stage 4: RAG Integration**

   Retrieve relevant documentation and monitoring policies for document-based questions.
5. **Stage 5: Evaluation and Prompt Refinement**

   Test against a held-out dataset, analyze errors, and refine prompts, schemas, and analytical tools.
6. **Stage 6: Optional Supervised Fine-Tuning**

   Fine-tune only if the baseline has a specific, measurable weakness that fine-tuning is likely to address.

The most important principle is that the LLM does not learn the changing sensor readings through training. It retrieves current data from the Data Warehouse at query time.

# **5. Final recommended stack for your FYP**

Practical recommendation

| Area                         | Recommended technology / methodology                         |
| ---------------------------- | ------------------------------------------------------------ |
| Operational database         | PostgreSQL                                                   |
| Data Warehouse               | PostgreSQL Star Schema                                       |
| Warehouse design methodology | Kimball Dimensional Modeling                                 |
| Data processing              | Python + Pandas                                              |
| ETL methodology              | Extract, Transform, Load                                     |
| Database connection          | SQLAlchemy                                                   |
| Backend API                  | FastAPI                                                      |
| Business analytics           | SQL + Pandas                                                 |
| AI model                     | LLM API                                                      |
| VBI methodology              | Controlled NL2SQL + Tool Calling                             |
| AI knowledge enhancement     | RAG                                                          |
| AI refinement                | Prompt Engineering + Evaluation; optional SFT                |
| Data visualization           | React TypeScript + Recharts                                  |
| AI output validation         | Pydantic                                                     |
| Testing                      | pytest + numerical accuracy + groundedness + RBAC evaluation |

**My recommendation:** Don't make fine-tuning your main AI methodology at the beginning. Your most defensible technical contribution is the combination of a well-designed data warehouse, controlled natural-language analytics, accurate SQL-based computation, and grounded AI insight generation.

For a formal FYP methodology chapter, you can organize it into:

1. Data Collection and Integration
2. Data Warehouse Design
3. ETL and Data Preprocessing
4. Virtual BI Development
5. AI Model Configuration and Refinement
6. Analytics and Visualization
7. System Evaluation and Testing

I can also help turn these into a formal **Chapter 3: Research Methodology and System Development Methodology** for your Armstrong FYP.