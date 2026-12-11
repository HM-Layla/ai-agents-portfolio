"""Interactive chat over the knowledge base: python -m projects.rag_agent"""
from .agent import build_agent


def main() -> None:
    agent = build_agent()
    history: list = []
    print("Ask about the knowledge base (Ctrl+C to quit).")
    while True:
        q = input("\nyou > ").strip()
        if not q:
            continue
        result = agent.run(q, history=history)
        history = result.messages
        print(f"agent > {result.text}\n  ({result.trace['steps']} steps, ${result.trace['cost_usd']})")


if __name__ == "__main__":
    main()
