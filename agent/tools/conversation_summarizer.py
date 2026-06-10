"""
日志与记忆层中间件 —— 对话上下文摘要压缩。

当对话轮数超过 MAX_ROUNDS（30 轮）时，将前 50% 轮次的对话压缩为一则摘要，
替换原始消息插入到上下文前面，避免上下文过长导致性能下降和 token 浪费。

一轮对话 = 用户提问一次 + AI 回答一次（可能包含中间工具调用）。
"""

from langchain.agents.middleware import before_model
from langchain_core.messages import SystemMessage, HumanMessage

from model.factory import chat_model
from utils.logger_handler import logger

# ---------------------------------------------------------------------------
# 配置
# ---------------------------------------------------------------------------

MAX_ROUNDS = 30            # 对话轮数阈值（超过此值触发压缩）
COMPRESS_RATIO = 0.5       # 压缩比例（前 50%）

# runtime.context 标记键（防止同一次请求重复压缩）
_SUMMARIZE_KEY = "__conversation_summarized__"

# ---------------------------------------------------------------------------
# 辅助函数
# ---------------------------------------------------------------------------


def _count_rounds(messages: list) -> int:
    """统计对话轮数（以 user 消息为准）。"""
    return sum(1 for m in messages if getattr(m, 'type', '') == 'human')


def _build_conversation_text(messages: list) -> str:
    """将消息列表转成可供摘要的纯文本。"""
    lines = []
    for m in messages:
        msg_type = getattr(m, 'type', '')
        if msg_type == 'human':
            role = '用户'
        elif msg_type == 'ai':
            role = '助手'
        elif msg_type == 'tool':
            # 工具消息只保留首行关键信息
            content = getattr(m, 'content', '')
            if content:
                first_line = content.split('\n')[0]
                lines.append(f"[系统调用工具，结果]: {first_line[:120]}")
            continue
        else:
            continue

        content = getattr(m, 'content', '') or ''
        if content.strip():
            lines.append(f"{role}: {content.strip()}")

    return '\n'.join(lines)


def _summarize_messages(messages: list) -> str:
    """调用模型生成对话历史摘要。"""
    conversation_text = _build_conversation_text(messages)

    if not conversation_text.strip():
        logger.warning('[summarizer] 待压缩的消息无可提取文本，跳过摘要。')
        return ''

    prompt = HumanMessage(content=f"""请用 3-5 句简洁的段落总结以下用户与AI助手的对话历史。
保留关键信息：用户身份/偏好、讨论的核心话题、做出的决定、待处理的请求。

对话历史：
{conversation_text}

历史对话摘要：""")

    try:
        prompt_len = len(conversation_text)
        logger.info(f'[summarizer] 准备生成摘要，输入文本长度: {prompt_len} 字符')
        result = chat_model.invoke([prompt])
        summary = result.content.strip() if result.content else ''
        logger.info(f'[summarizer] 摘要生成成功，输入 {prompt_len} 字符 → 摘要 {len(summary)} 字符')
        return summary
    except Exception as e:
        logger.error(f'[summarizer] 摘要生成失败: {e}', exc_info=True)
        return ''

# ---------------------------------------------------------------------------
# 中间件
# ---------------------------------------------------------------------------


@before_model
def conversation_summarizer(state: dict, runtime) -> dict | None:
    """
    每次模型调用前检查对话轮数。
    超过阈值时压缩前 50% 的对话为摘要，替换原始消息。
    同一请求仅执行一次。
    """
    if runtime.context.get(_SUMMARIZE_KEY):
        return None

    messages = state.get('messages', [])
    total_rounds = _count_rounds(messages)

    if total_rounds <= MAX_ROUNDS:
        return None

    # 标记已执行，同一次请求不再重复压缩
    runtime.context[_SUMMARIZE_KEY] = True

    # 找到前 50% 轮次的分割点
    user_indices = [
        i for i, m in enumerate(messages)
        if getattr(m, 'type', '') == 'human'
    ]
    split_rounds = int(total_rounds * COMPRESS_RATIO)
    split_idx = user_indices[split_rounds]

    old_msgs = messages[:split_idx]
    recent_msgs = messages[split_idx:]

    logger.info(
        f'[summarizer] 对话已达 {total_rounds} 轮，'
        f'压缩前 {split_rounds} 轮 ({len(old_msgs)} 条消息) → {len(recent_msgs)} 条消息保留'
    )

    summary = _summarize_messages(old_msgs)
    if not summary:
        # 摘要生成失败时仍然保留旧消息，避免丢失上下文
        logger.warning('[summarizer] 摘要为空，保持原始消息不变。')
        return None

    summary_msg = SystemMessage(content=(
        '[历史对话摘要]\n'
        '以下是之前对话的压缩摘要，请在后续对话中利用这些信息理解用户意图：\n\n'
        f'{summary}'
    ))

    # 返回修改后的消息列表：摘要 + 后50%轮次
    return {'messages': [summary_msg] + recent_msgs}
