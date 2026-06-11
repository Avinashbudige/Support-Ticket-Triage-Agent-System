"""LLM client with prompt engineering for triage tasks."""
from typing import Dict, Any, Optional
from dataclasses import dataclass
from langchain_openai import ChatOpenAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import JsonOutputParser


@dataclass
class LLMConfig:
    """Configuration for LLM client."""
    model: str = "gpt-4o-mini"
    temperature: float = 0.1
    max_tokens: int = 500
    timeout: float = 10.0


class LLMClient:
    """Wrapper for LLM interactions with structured output parsing."""

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or LLMConfig()
        self.llm = ChatOpenAI(
            model=self.config.model,
            temperature=self.config.temperature,
            max_tokens=self.config.max_tokens,
            timeout=self.config.timeout,
            model_kwargs={"response_format": {"type": "json_object"}}
        )
        self._setup_prompts()

    def _setup_prompts(self):
        """Initialize prompt templates for each triage stage."""
        
        self.classification_prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a support ticket classification expert.
Analyze the ticket and classify it into exactly one category.

Categories:
- billing: Payment, refunds, invoices, subscription issues
- technical: Bugs, errors, integration problems, performance
- account: Login, access, profile, security issues
- feature_request: Product improvements, new capabilities
- bug: Software defects, crashes, errors
- general: Other inquiries, feedback, miscellaneous

Return JSON with:
- category: (one of the above)
- confidence: (0.0 to 1.0)
- reasoning: (brief explanation, 1-2 sentences)"""),
            ("human", "Ticket from {customer_name} ({customer_tier} tier):\n{ticket_text}")
        ])

        self.prioritization_prompt = ChatPromptTemplate.from_messages([
            ("system", """Assign priority based on customer tier and issue severity.

Priority rules:
- P1 (Critical): Enterprise + billing/technical outage, or explicit "urgent"
- P2 (High): Pro/Enterprise + significant impact, or free tier + widespread issue
- P3 (Medium): Standard issues, non-blocking
- P4 (Low): Feature requests, general inquiries

Return JSON with:
- priority: (P1/P2/P3/P4)
- escalate: (true if human review needed - ambiguous, sensitive, or high-stakes)
- confidence: (0.0 to 1.0)
- reasoning: (brief explanation)"""),
            ("human", "Category: {category}\nCustomer tier: {customer_tier}\nText: {ticket_text}")
        ])

        self.summarization_prompt = ChatPromptTemplate.from_messages([
            ("system", "Summarize the support issue in 1 sentence (max 20 words)."),
            ("human", "{ticket_text}")
        ])

    async def classify(self, ticket: Dict[str, Any]) -> Dict[str, Any]:
        """Classify ticket into category."""
        chain = self.classification_prompt | self.llm | JsonOutputParser()
        return await chain.ainvoke({
            "customer_name": ticket["customer_name"],
            "customer_tier": ticket["customer_tier"],
            "ticket_text": ticket["ticket_text"]
        })

    async def prioritize(self, ticket: Dict[str, Any], category: str) -> Dict[str, Any]:
        """Assign priority based on classification and context."""
        chain = self.prioritization_prompt | self.llm | JsonOutputParser()
        return await chain.ainvoke({
            "category": category,
            "customer_tier": ticket["customer_tier"],
            "ticket_text": ticket["ticket_text"]
        })

    async def summarize(self, ticket_text: str) -> str:
        """Generate concise summary."""
        chain = self.summarization_prompt | self.llm
        result = await chain.ainvoke({"ticket_text": ticket_text})
        return result.content.strip()
