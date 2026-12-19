from dataclasses import dataclass
from typing import Any


CACHE_PREFIX = "runtime_setting:"


@dataclass(frozen=True)
class SettingDefinition:
    key: str
    group: str
    label: str
    kind: str
    default: Any
    help_text: str = ""


GROUP_LABELS = {
    "dify": "Dify 接入",
    "assistant": "助手",
    "email": "邮箱服务器",
    "site": "部署地址",
}

DIFY_CHATFLOW = {
    "label": "Dify Chatflow",
    "api_base_setting": "dify.chatflow.api_base",
    "api_key_setting": "dify.chatflow.api_key",
}

DIFY_WORKFLOWS = {
    "assignment_generate": {
        "label": "布置作业 AI 出题",
        "api_base_setting": "dify.workflow.assignment_generate.api_base",
        "api_key_setting": "dify.workflow.assignment_generate.api_key",
    },
    "assignment_grade": {
        "label": "AI 辅助作业批改",
        "api_base_setting": "dify.workflow.assignment_grade.api_base",
        "api_key_setting": "dify.workflow.assignment_grade.api_key",
    },
}

SETTINGS = {
    "dify.enabled": SettingDefinition(
        key="dify.enabled",
        group="dify",
        label="启用智能体",
        kind="bool",
        default=True,
        help_text="关闭后聊天接口将返回不可用提示。",
    ),
    "dify.chatflow.api_base": SettingDefinition(
        key="dify.chatflow.api_base",
        group="dify",
        label="Chatflow API 地址",
        kind="text",
        default="",
        help_text="例如：https://api.dify.ai/v1",
    ),
    "dify.chatflow.api_key": SettingDefinition(
        key="dify.chatflow.api_key",
        group="dify",
        label="Chatflow API Key",
        kind="secret",
        default="",
        help_text="用于 Dify Chatflow 对话应用，留空表示不修改。",
    ),
    "dify.workflow.assignment_generate.api_base": SettingDefinition(
        key="dify.workflow.assignment_generate.api_base",
        group="dify",
        label="AI 出题工作流 API 地址",
        kind="text",
        default="",
        help_text="留空时使用上方 Chatflow API 地址。",
    ),
    "dify.workflow.assignment_generate.api_key": SettingDefinition(
        key="dify.workflow.assignment_generate.api_key",
        group="dify",
        label="AI 出题工作流 API Key",
        kind="secret",
        default="",
        help_text="留空表示不修改。",
    ),
    "dify.workflow.assignment_grade.api_base": SettingDefinition(
        key="dify.workflow.assignment_grade.api_base",
        group="dify",
        label="AI 批改工作流 API 地址",
        kind="text",
        default="",
        help_text="留空时使用上方 Chatflow API 地址。",
    ),
    "dify.workflow.assignment_grade.api_key": SettingDefinition(
        key="dify.workflow.assignment_grade.api_key",
        group="dify",
        label="AI 批改工作流 API Key",
        kind="secret",
        default="",
        help_text="用于 AI 辅助作业批改，留空表示不修改。",
    ),
    "assistant.welcome_text": SettingDefinition(
        key="assistant.welcome_text",
        group="assistant",
        label="助手欢迎语",
        kind="text",
        default="我是 ClassAgent 班级助手，可以帮你查询班级信息、课程资料和学习建议。",
        help_text="显示在智能体欢迎区域。",
    ),
    "email.enabled": SettingDefinition(
        key="email.enabled",
        group="email",
        label="启用邮件发送",
        kind="bool",
        default=False,
        help_text="关闭后不通过邮箱服务器发送邮件。",
    ),
    "email.host": SettingDefinition(
        key="email.host",
        group="email",
        label="SMTP 服务器",
        kind="text",
        default="",
        help_text="例如：smtp.example.com",
    ),
    "email.port": SettingDefinition(
        key="email.port",
        group="email",
        label="SMTP 端口",
        kind="text",
        default="587",
        help_text="常用端口：587（STARTTLS）或 465（SSL）。",
    ),
    "email.username": SettingDefinition(
        key="email.username",
        group="email",
        label="邮箱账号",
        kind="text",
        default="",
        help_text="SMTP 登录账号。",
    ),
    "email.password": SettingDefinition(
        key="email.password",
        group="email",
        label="邮箱密码 / 授权码",
        kind="secret",
        default="",
        help_text="留空表示不修改。",
    ),
    "email.use_tls": SettingDefinition(
        key="email.use_tls",
        group="email",
        label="启用 TLS",
        kind="bool",
        default=True,
        help_text="使用 STARTTLS 加密连接。",
    ),
    "email.from_email": SettingDefinition(
        key="email.from_email",
        group="email",
        label="发件人地址",
        kind="text",
        default="",
        help_text="例如：ClassAgent <noreply@example.com>",
    ),
    "site.base_url": SettingDefinition(
        key="site.base_url",
        group="site",
        label="部署地址",
        kind="text",
        default="",
        help_text="用于生成邮件跳转链接，留空时使用当前请求地址。",
    ),
}
