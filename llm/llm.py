from langchain_google_genai import ChatGoogleGenerativeAI
from config import Config
from langchain_openai import ChatOpenAI



def get_gemini():
    api_key = Config.OPENAI_API_KEY

    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY must be set."
        )

    return ChatOpenAI(
        model=Config.OPENAI_MODEL,
        api_key=api_key,
        base_url="https://api.openai.com/v1",
        use_responses_api=True,
        reasoning={"effort":  "medium"},
        temperature=0.0,
    )