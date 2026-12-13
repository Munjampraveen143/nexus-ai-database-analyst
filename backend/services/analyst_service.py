
from agents.ollama_agent import DatabaseAnalystAgent


class AnalystService:

    def __init__(self):
        self.agent = DatabaseAnalystAgent()

    async def process_question(self, question: str):
        if not question or not question.strip():
            raise ValueError("Question cannot be empty.")

        if len(question) > 5000:
            raise ValueError("Question is too long.")

        return await self.agent.ask(question.strip())


analyst_service = AnalystService()
