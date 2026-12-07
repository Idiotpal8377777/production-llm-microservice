from litellm.router  import Router 
from app.core.config import settings 

llm_router = Router(
    model_list = [
        {"model_name": "retension_primary",
         "litellm_params": {
             "model": "gemini/gemini-3.6-flash",
                "api_key": settings.LLM_API_KEY,
                "timeout": 5,
         },
        },
        ## you can add more models in the same way , also from different providers after adding their api keys in config/settings .
        {"model_name": "retension_fallback",
         "litellm_params": {
             "model": "gemini/gemini-3.5-flash-lite",
             "api_key": settings.LLM_API_KEY,
             "timeout": 5,
         }}
    ],
    fallbacks=[{"retension_primary": ["retension_fallback"]}],
    num_retries = 1,
)