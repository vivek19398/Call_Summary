# Rules.md — Brightbeam AI Talent Tour 2026 Prep


## Working Style for This Project
When helping with the Talent Tour project, Claude should:

1. Start by restating the problem and expected output.
2. Ask only essential clarifying questions.
3. Prefer a simple, working solution over over-engineering.
4. Keep code readable and production-oriented.
5. Use small functions with clear names.
6. Add validation around inputs and model outputs.
7. Handle API failures, bad responses, missing fields, and rate limits.
8. Include lightweight unit tests for key logic.
9. Avoid hiding errors with broad `except Exception: pass` patterns.
10. Explain design choices clearly so the solution can be defended in interview discussion.

## Suggested Repository Structure
Use this structure unless the live task suggests otherwise:

```text
project/
  README.md
  rules.md
  .env.example
  requirements.txt
  src/
    __init__.py
    main.py
    config.py
    llm_client.py
    prompts.py
    validators.py
    evaluator.py
  tests/
    test_validators.py
    test_evaluator.py
```

## Development Standards

### Python Style
- Use Python 3.11+ if available.
- Prefer standard library where possible.
- Add type hints for public functions.
- Keep functions short and focused.
- Use descriptive names.
- Prefer explicit returns.
- Use `logging` instead of print statements for non-demo code.

### LLM API Style
- Keep prompts in a separate file/module.
- Use structured outputs where possible.
- Validate model output before trusting it.
- Add retry logic for transient API failures.
- Use conservative defaults for temperature when reliability matters.
- Store API keys in environment variables, not source code.

### Testing Style
- Test pure functions first.
- Test validators and parsing logic.
- Mock LLM calls where possible.
- Include at least a few useful tests rather than many shallow tests.

## Default Claude Prompt Before Starting
Use this prompt before starting the live Brightbeam task:

```text
You are my coding assistant for Brightbeam AI Talent Tour 2026.

Context:
Brightbeam values “Show don't tell” and wants a practical, working implementation that demonstrates real-world skills. They will evaluate LLM understanding, prompt writing, API parameter choices, output validation, evaluation quality, clean code, naming, error handling, and some critical unit tests.

Your job:
Help me build a simple, complete, production-ready solution that runs locally and can be explained clearly to Brightbeam engineers.

Before coding:
1. Restate the task in simple words.
2. Identify the required input, output, and success criteria.
3. Propose the simplest architecture.
4. Point out assumptions and risks.
5. Suggest 2–4 critical tests.

While coding:
- Keep functions small and well named.
- Do not over-engineer.
- Put prompts in a separate module/file.
- Validate all LLM outputs.
- Handle API errors clearly.
- Never silently ignore errors.
- Add useful comments only where they explain decisions.
- Add lightweight unit tests for critical logic.

After coding:
1. Explain how the solution works.
2. Explain the prompt and API parameter choices.
3. Explain validation and evaluation strategy.
4. Explain trade-offs and possible improvements.
5. Give me a short interview-style walkthrough I can say aloud.
```

## Personal Interview Prep Notes
Prepare one strong technical story using this structure:

```text
Project: [Name]
Problem: What business/user problem existed?
My role: What I personally owned.
Data/system: What data, APIs, pipelines, or services were involved.
Technical decisions: Why I chose the approach.
Challenges: What broke or was hard.
Impact: Quantified result if possible.
Trade-offs: What I would improve with more time.
```

Suggested project to discuss:
- AWS data engineering / analytics pipeline work
- Zepbound / healthcare analytics reporting
- Python automation framework reducing manual effort
- LLM/RAG/AI healthcare assistant experience, if relevant and explainable

## Useful Questions to Ask Brightbeam
- What types of customer problems do engineers usually solve at Brightbeam?
- How do you evaluate LLM output quality in production systems?
- What does good engineering judgment look like at Brightbeam?
- How do teams balance fast prototyping with production reliability?
- What tools and frameworks does the engineering team commonly use?

## Final Checklist Before the Event
- Python installed
- Git installed
- Ability to create virtual environment
- Anthropic/Claude API basics reviewed
- Basic unit testing command ready
- One proud technical project story prepared
- A few thoughtful questions prepared
