"""
文件上传服务 - 处理文件上传、校验、解析和缓存的业务逻辑。
"""

import os
import uuid
from typing import Optional
from fastapi import UploadFile
from utils.logger_handler import logger
from utils.file_handler import pdf_loader, txt_loader


class FileUploadService:
    """文件上传服务类，封装文件处理的核心业务逻辑。"""

    # 配置常量
    UPLOAD_DIR = "data/uploads"
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    ALLOWED_EXTENSIONS = {"txt", "pdf"}

    def __init__(self):
        # file_id → {name, size, content}
        self._file_store: dict = {}

    def validate_file_extension(self, filename: str) -> tuple[bool, str]:
        """
        校验文件扩展名是否允许。

        Args:
            filename: 文件名

        Returns:
            (是否有效, 错误消息或扩展名)
        """
        ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
        if ext not in self.ALLOWED_EXTENSIONS:
            return False, f"仅支持 {', '.join(self.ALLOWED_EXTENSIONS)} 文件，收到: .{ext}"
        return True, ext

    def validate_file_size(self, content: bytes) -> tuple[bool, str]:
        """
        校验文件大小是否在限制范围内。

        Args:
            content: 文件内容（字节）

        Returns:
            (是否有效, 错误消息)
        """
        if len(content) > self.MAX_FILE_SIZE:
            return False, f"文件大小 {len(content) / 1024 / 1024:.1f}MB 超过上限 10MB"
        return True, ""

    def extract_text_from_file(self, temp_path: str, ext: str) -> tuple[bool, str]:
        """
        从文件中提取文本内容。

        Args:
            temp_path: 临时文件路径
            ext: 文件扩展名

        Returns:
            (是否成功, 提取的文本或错误消息)
        """
        try:
            if ext == "pdf":
                docs = pdf_loader(temp_path)
            else:
                docs = txt_loader(temp_path)
            text = "\n\n".join(doc.page_content for doc in docs if doc.page_content)

            if not text.strip():
                return False, "文件中未提取到有效文本"

            return True, text
        except Exception as e:
            logger.error(f"[upload] 文件解析失败: {e}", exc_info=True)
            return False, f"文件解析失败: {str(e)}"

    async def process_upload(self, file: UploadFile) -> dict:
        """
        处理文件上传的完整流程：校验 → 存储 → 解析 → 缓存。

        Args:
            file: FastAPI UploadFile 对象

        Returns:
            包含 file_id, name, size 的字典

        Raises:
            ValueError: 当文件校验失败时
            OSError: 当文件写入失败时
        """
        filename = file.filename or "unknown"

        # 1. 校验扩展名
        is_valid, result = self.validate_file_extension(filename)
        if not is_valid:
            raise ValueError(result)
        ext = result

        # 2. 读取并校验文件大小
        content = await file.read()
        is_valid, error_msg = self.validate_file_size(content)
        if not is_valid:
            raise ValueError(error_msg)

        # 3. 生成文件ID并创建临时文件
        file_id = uuid.uuid4().hex
        os.makedirs(self.UPLOAD_DIR, exist_ok=True)
        temp_path = os.path.join(self.UPLOAD_DIR, f"{file_id}_{filename}")

        try:
            with open(temp_path, "wb") as f:
                f.write(content)
        except OSError as e:
            logger.error(f"[upload] 临时文件写入失败: {e}")
            raise OSError("服务器写入失败") from e

        # 4. 提取文本
        try:
            success, result = self.extract_text_from_file(temp_path, ext)
            if not success:
                raise ValueError(result)
            text = result
        finally:
            # 清理临时文件
            if os.path.exists(temp_path):
                os.remove(temp_path)

        # 5. 缓存文件内容
        self._file_store[file_id] = {
            "name": filename,
            "size": len(content),
            "content": text,
        }

        logger.info(
            f"[upload] {filename} → id={file_id}, "
            f"大小 {len(content) / 1024:.1f}KB, 提取文本 {len(text)} 字符"
        )

        return {
            "id": file_id,
            "name": filename,
            "size": len(content),
        }

    def get_file_content(self, file_id: str) -> Optional[dict]:
        """
        根据 file_id 获取缓存的文件信息。

        Args:
            file_id: 文件ID

        Returns:
            文件信息字典（包含 name, size, content），不存在则返回 None
        """
        return self._file_store.get(file_id)

    def remove_file_content(self, file_id: str) -> bool:
        """
        移除指定文件的缓存（应对前端取消上传）。

        Args:
            file_id: 文件ID

        Returns:
            是否成功删除（文件不存在时返回 False）
        """
        if file_id in self._file_store:
            name = self._file_store[file_id].get("name", "unknown")
            del self._file_store[file_id]
            logger.info(f"[upload] 文件缓存已移除: {name} (id={file_id})")
            return True
        return False

    def clear_cache(self):
        """清空全部文件缓存。"""
        count = len(self._file_store)
        self._file_store.clear()
        logger.info(f"[upload] 已清空 {count} 个文件缓存")


# 全局单例实例
# file_upload_service = FileUploadService()
