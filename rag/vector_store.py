import os
from langchain_core.documents import Document
from utils.config_handler import chroma_config
from langchain_chroma import Chroma
from model.factory import embedding_model,chat_model
from langchain_text_splitters import RecursiveCharacterTextSplitter
from utils.path_tool import get_abs_path
from utils.file_handler import pdf_loader,txt_loader,listdir_with_allowed_type,get_file_md5_hex
from utils.logger_handler import logger


class VectorStoreService:
    def __init__(self):
        self.vector_store = Chroma(
            collection_name=chroma_config["collection_name"],
            embedding_function=embedding_model,
            persist_directory=chroma_config["persist_directory"]
        )

        self.spliter = RecursiveCharacterTextSplitter(
            chunk_size = chroma_config["chunk_size"],
            chunk_overlap = chroma_config["chunk_overlap"],
            separators = chroma_config["separators"],
            length_function = len
        )


    def get_retriever(self):
        return self.vector_store.as_retriever(search_kwargs={"k": chroma_config["k"]})


    def load_document(self) -> None:
        """
        从数据文件夹内读取数据文件，转为向量存入向量库
        要计算文件的md5做去重
        """

        def check_md5(md5_str: str):
            """检查传入的md5字符串是否已经被处理过了"""
            # md5 文件不存在
            if not os.path.exists(get_abs_path(chroma_config["md5_hex_store"])):
                with open(get_abs_path(chroma_config["md5_hex_store"]), 'w', encoding='utf-8'):
                    pass

                return False

            # md5 文件存在
            with open(get_abs_path(chroma_config["md5_hex_store"]), 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()

                    if line == md5_str:
                        return True

            return False


        def save_md5(md5_str: str):
            """将传入的md5字符串，记录到文件内保存"""
            with open(get_abs_path(chroma_config["md5_hex_store"]), 'a', encoding="utf-8") as f:
                f.write(md5_str + "\n")
        


        def get_file_docs(path: str) -> list[Document]:
            if path.endswith("txt"):
                return txt_loader(path)

            if path.endswith("pdf"):
                return pdf_loader(path)

            return []


        allowed_file_path = listdir_with_allowed_type(
            get_abs_path(chroma_config["data_path"]),
            tuple(chroma_config["allow_knowledge_file_type"])
        )#得到tuple(files)


        for path in allowed_file_path:
            #获取文件的md5
            md5_hex = get_file_md5_hex(path)

            if check_md5(md5_hex):
                logger.info(f"[加载知识库]{path}内容已经存在于知识库内，跳过")
                continue

            

            try:
                docs: list[Document] = get_file_docs(path)

                if not docs:
                    logger.warning(f"[加载知识库]{path}内没有有效文本，跳过")
                    continue

                spliter_docs: list[Document] = self.spliter.split_documents(docs)

                if not spliter_docs: 
                    logger.warning(f"[加载知识库]{path}分片后没有有效文本，跳过")
                    continue

                #将内容存入向量库，再保存MD5否则会出现MD5保存但向量库中没有保存的情况（若前面出错）
                self.vector_store.add_documents(spliter_docs)

                save_md5(md5_hex)

                logger.info(f"[加载知识库]{path}内容加载成功")

            except Exception as e:
                #exc_info为True会记录详细的报错堆栈，如果为False仅记录报错信息本身
                logger.error(f"[加载知识库]{path}加载失败：{str(e)}",exc_info=True)
                continue


# if __name__ =="__main__":
#     vs = VectorStoreService()
#     vs.load_document()
#     retriever = vs.get_retriever()
#     res = retriever.invoke("迷路")
#     for r in res:
#         print("="*40)
#         print(r.page_content)    
#         print("="*40)       

if __name__ == "__main__":
    vs = VectorStoreService()

    vs.load_document()

    print("向量库文档数量：", vs.vector_store._collection.count())

    retriever = vs.get_retriever()

    res = retriever.invoke("迷路")

    print("检索结果数量：", len(res))
    print("res =", res)

    for r in res:
        print("=" * 40)
        print(r.page_content)
        print("=" * 40)