import os


def resolve_within_root(root: str, *parts: str) -> str:
    """把用户提供的路径片段解析到 root 内，越界立即抛 ValueError。"""
    root_path = os.path.realpath(root)
    candidate = os.path.realpath(os.path.join(root_path, *parts))
    try:
        inside = os.path.commonpath([root_path, candidate]) == root_path
    except ValueError:
        inside = False
    if not inside:
        raise ValueError("Path traversal detected")
    return candidate
