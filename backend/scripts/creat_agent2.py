from backend.scripts import create_agent


agent = create_agent(
    model="openai:gpt-4o-mini",
    system_prompt="You are a helpful assistant. Use tools when needed. Keep replies short.",
)


if __name__ == "__main__":
    result = agent.invoke(
        {"messages": [{"role": "user", "content": "What's the weather in Paris?"}]}
    )
    print(result["messages"][-1].content)
