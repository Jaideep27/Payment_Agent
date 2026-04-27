"""
CLI demo runner for the Payment Collection Agent.
Usage: python main.py
"""
import sys
from dotenv import load_dotenv

load_dotenv()

from agent import Agent  # noqa: E402


def main():
    print("=" * 62)
    print("  Payment Collection Agent  —  type 'quit' to exit")
    print("=" * 62)

    agent = Agent()
    response = agent.next("Hello")
    print(f"\nAgent: {response['message']}\n")

    while True:
        try:
            user_input = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nSession ended.")
            sys.exit(0)

        if not user_input:
            continue

        if user_input.lower() in ("quit", "exit", "q"):
            print("Session ended.")
            break

        response = agent.next(user_input)
        print(f"\nAgent: {response['message']}\n")


if __name__ == "__main__":
    main()
