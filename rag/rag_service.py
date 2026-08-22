"""
总结服务类：用户提问，搜索参考资料，将提问和参考资料提交给模型，让模型总结回复
"""

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from rag.vector_store import VectorStoreService
from utils.prompt_loader import load_rag_prompts
from langchain_core.prompts import PromptTemplate
from model.factory import chat_model


def print_prompt(prompt):
    print("="*40)
    print(prompt.to_string())
    print("="*40)
    return prompt
    


class RagSummarizeService(object):
    def __init__(self):
        self.vector_store = VectorStoreService()
        self.retriever = self.vector_store.get_retriever()
        self.prompt_text = load_rag_prompts()
        self.prompt_template = PromptTemplate.from_template(self.prompt_text)
        self.model = chat_model
        self.chain = self.get_chain()


    def get_chain(self):
        chain = self.prompt_template | print_prompt | self.model | StrOutputParser()
        return chain


    def retriever_docs(self, query: str) -> list[Document]:
        return self.retriever.invoke(query)


    def rag_summarize(self, query: str) -> str:

        # 1. 根据用户问题检索相关 Document
        context_docs = self.retriever_docs(query)

        # 2. 准备用来保存每一条参考资料
        content_list = []

        # 3. 遍历检索结果
        for count, doc in enumerate(context_docs, start=1):

            content_list.append(
                f"【参考资料】{count}: "
                f"{doc.page_content}\n"
                f"参考元数据: {doc.metadata}"
            )

        # 4. 把所有参考资料拼成一个字符串
        content = "\n\n".join(content_list)

        # 5. 交给 PromptTemplate
        return self.chain.invoke({"input": query, "context": content})

if __name__ =="__main__":
    rag = RagSummarizeService()

    print(rag.rag_summarize("小户型适合哪种扫地机器人"))