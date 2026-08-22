"""
为整个工程提供统一的绝对路径
"""
import os

def get_project_root() -> str:
    """获取工程所在根目录"""

    #获取当前文件的绝对路径
    current_file = os.path.abspath(__file__)
  

    #获取当前文件所在的文件夹路径
    current_dir = os.path.dirname(current_file)
  
    #获取根目录
    return os.path.dirname(current_dir)



def get_abs_path(relative_path: str) -> str:
    """
    传递相对路径获得绝对路径
    """

    project_root = get_project_root()
    return os.path.join(project_root,relative_path)






#测试
if __name__ == "__main__":
    print(get_abs_path("config/config.txt"))