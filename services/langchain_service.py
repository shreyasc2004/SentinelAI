import os
from langchain_openai import ChatOpenAI
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import JsonOutputParser
from pydantic import BaseModel, Field

class AIAnalysisResult(BaseModel):
    explanation: str = Field(description="A plain English explanation of why the error occurred.")
    suggested_fix: str = Field(description="A markdown code snippet showing how to fix the error.")

def analyze_error(error_type: str, error_message: str, stack_trace: str, context_locals: str, source_code_context: str | None = None, recent_logs: str | None = None) -> AIAnalysisResult:
    # Initialize the LLM (ensure OPENROUTER_API_KEY is in .env)
    llm = ChatOpenAI(
        model="nvidia/nemotron-3-ultra-550b-a55b:free",
        temperature=0.2, # Low temperature for more deterministic, factual fixes
        openai_api_key=os.getenv("OPENROUTER_API_KEY"),
        openai_api_base="https://openrouter.ai/api/v1",
    )
    
    parser = JsonOutputParser(pydantic_object=AIAnalysisResult)
    
    prompt = PromptTemplate(
        template="""You are an expert software debugging assistant.
Analyze the following application crash and provide an explanation and a suggested code fix.

Error Type: {error_type}
Error Message: {error_message}

Stack Trace:
{stack_trace}

Context (Local Variables):
{context_locals}

Recent Application Logs:
{recent_logs}

Source Code Context (Multiple Files):
{source_code_context}

{format_instructions}""",
        input_variables=["error_type", "error_message", "stack_trace", "context_locals", "source_code_context", "recent_logs"],
        partial_variables={"format_instructions": parser.get_format_instructions()},
    )
    
    chain = prompt | llm | parser
    
    try:
        response = chain.invoke({
            "error_type": error_type,
            "error_message": error_message,
            "stack_trace": stack_trace,
            "context_locals": context_locals or "No local variables provided.",
            "source_code_context": source_code_context or "No source code provided.",
            "recent_logs": recent_logs or "No recent logs provided."
        })
        return AIAnalysisResult(**response)
    except Exception as e:
        # Fallback if LLM fails
        return AIAnalysisResult(
            explanation=f"AI Analysis failed: {str(e)}",
            suggested_fix="Unable to generate fix at this time."
        )
