from abc import ABC, abstractmethod

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_qwq import ChatQwen
from langchain_community.embeddings import DashScopeEmbeddings

from utils.config_handler import rag_config


class BaseModelFactory(ABC):

    @abstractmethod
    def generator(self) -> Embeddings | BaseChatModel:
        pass


class ChatModelFactory(BaseModelFactory):

    def generator(self) -> BaseChatModel:
        return ChatQwen(
            model=rag_config["chat_model_name"],
            base_url=rag_config["base_url"]
        )


class EmbeddingsFactory(BaseModelFactory):

    def generator(self) -> Embeddings:
        return DashScopeEmbeddings(model="text-embedding-v4")


chat_model = ChatModelFactory().generator()
embedding_model = EmbeddingsFactory().generator()