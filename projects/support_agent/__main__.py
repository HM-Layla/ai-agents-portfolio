"""Chat with the support agent. Refunds pause for your approval in the terminal.

    python -m projects.support_agent
Try: "Hi, I'm ada@example.com, I was charged twice for Team, can I get a refund?"
"""
from agentkit import ask_in_terminal

from .agent import build_agent


def main() -> None:
    agent = build_agent(approve=ask_in_terminal)
    history: list = []
    print("Helio Cloud support (Ctrl+C to quit)")
    while True:
        msg = input("\ncustomer > ").strip()
        if msg:
            result = agent.run(msg, history=history)
            history = result.messages
            print(f"agent > {result.text}")


if __name__ == "__main__":
    main()
