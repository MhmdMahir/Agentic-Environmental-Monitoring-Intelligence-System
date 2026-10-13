"""Run the chatbot eval for one variant.   cd backend && python -m evals.run_eval --variant baseline [--limit 2]

Needs: the MLflow server (docker compose up -d mlflow), the dev Postgres and Casdoor, and in backend/.env
or the shell: GOOGLE_API_KEY, EVAL_OWNER, EVAL_USER (a real Casdoor org and user in the dev DB).
"""

import argparse
import os
import sys

import requests

from evals.dataset import DATASET
from evals.variants import VARIANTS

MLFLOW_URI = os.environ.get("MLFLOW_TRACKING_URI", "http://localhost:5001")


def missing_config(env: dict, server_up: bool) -> list[str]:
    problems = [f"{k} is not set" for k in ("GOOGLE_API_KEY", "EVAL_OWNER", "EVAL_USER") if not env.get(k)]
    if not server_up:
        problems.append(f"MLflow server not reachable at {MLFLOW_URI} (run: docker compose up -d mlflow)")
    return problems


def _server_up() -> bool:
    try:
        return requests.get(f"{MLFLOW_URI}/health", timeout=3).ok
    except requests.RequestException:
        return False


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--variant", required=True, choices=sorted(VARIANTS))
    parser.add_argument("--limit", type=int, help="only run the first N questions")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be 1 or more")

    from src.chatbot.config import chatbot_settings  # reads backend/.env

    env = {**os.environ, "GOOGLE_API_KEY": chatbot_settings.GOOGLE_API_KEY}
    problems = missing_config(env, _server_up())
    if problems:
        sys.exit("Cannot start:\n- " + "\n- ".join(problems))
    os.environ["GEMINI_API_KEY"] = chatbot_settings.GOOGLE_API_KEY  # the MLflow "gemini:/" judge reads this

    import mlflow
    from evals.scorers import SCORERS
    from src.chatbot.model import build_agent, make_model
    from src.chatbot.tools import ChatContext

    variant = VARIANTS[args.variant]
    model = make_model(variant["model"], thinking_budget=variant.get("thinking_budget"))
    agent = build_agent(model, variant["system_prompt"], variant["tools"])
    ctx = ChatContext(owner=os.environ["EVAL_OWNER"], name=os.environ["EVAL_USER"])

    def predict(question: str) -> str:
        # No checkpointer, so every question starts with an empty history.
        return agent.invoke({"messages": [("user", question)]}, context=ctx)["messages"][-1].text

    mlflow.set_tracking_uri(MLFLOW_URI)
    mlflow.set_experiment("chatbot-eval")
    mlflow.langchain.autolog()  # records tool calls so right_tool and grounded can read them
    with mlflow.start_run(run_name=args.variant):
        mlflow.set_tag("variant", args.variant)
        mlflow.log_params(
            {
                "model": variant["model"],
                "thinking_budget": variant.get("thinking_budget", "default"),
                "tools": ",".join(t.name for t in variant["tools"]),
                "system_prompt": variant["system_prompt"] or "(none)",
            }
        )
        mlflow.genai.evaluate(data=DATASET[: args.limit], predict_fn=predict, scorers=SCORERS)
    print(f"Done. Compare runs at {MLFLOW_URI}")


if __name__ == "__main__":
    main()
