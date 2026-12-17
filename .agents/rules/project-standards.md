# Rule: Architecture, Safety & Testing Standards

1. **Synthetic Data Only**: All onboarding cases, documents, and risk profiles must be synthetic.
2. **Agent Boundaries**:
   - Specialised agents must use Pydantic-validated structured inputs and outputs.
   - Agents must not directly modify database case records or execute banking actions.
   - LLM recommendations must remain separate from human approval actions.
3. **Supervisor Control**: All agent execution, retries, failure handling, and trace logging are controlled by the custom Python supervisor.
4. **Testing**: Every backend phase must be verified with `pytest` before completion.
