"""Etapa 3: cria cada modelo de chat pelo nome, com a configuração certa de cada provedor."""

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama

MODELOS = {
    "ollama": "qwen2.5:3b",
    "groq": "openai/gpt-oss-120b",
    "gemini": "gemini-3.8-flash",
}


def criar(nome):
    """Devolve o modelo de chat do provedor `nome`, pronto para usar."""
    if nome == "ollama":
        return ChatOllama(model=MODELOS["ollama"], temperature=0)
    if nome == "groq":
        return ChatGroq(model=MODELOS["groq"], temperature=0, max_retries=0)
    if nome == "gemini":
        return ChatGoogleGenerativeAI(model=MODELOS["gemini"], max_retries=0)
    raise ValueError(f"modelo desconhecido: {nome}. Use um de {list(MODELOS)}")
