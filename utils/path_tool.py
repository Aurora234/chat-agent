import os


def get_project_root_path():
    current_file = os.path.abspath(__file__)
    current_dir = os.path.dirname(current_file)
    root_dir = os.path.dirname(current_dir)
    return root_dir

def get_abs_path(relative_path):
    """
    传递相对路径(相对于根目录)，得到绝对路径
    :param relative_path:
    :return:
    """
    root_dir = get_project_root_path()
    abs_path = os.path.join(root_dir, relative_path)
    # print("abs_path:", abs_path)
    return abs_path

