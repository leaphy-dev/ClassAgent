(function () {
    const button = document.getElementById("ai-generate-button");
    if (!button) {
        return;
    }

    const requirementInput = document.getElementById("ai-requirement");
    const status = document.getElementById("ai-generate-status");
    const errorBox = document.getElementById("ai-generate-error");
    const titleInput = document.getElementById(button.dataset.titleTarget);
    const contentInput = document.getElementById(button.dataset.contentTarget);
    const url = button.dataset.aiGenerateUrl;
    const originalLabel = button.textContent;

    function getCsrfToken() {
        const input = document.querySelector(
            'input[name="csrfmiddlewaretoken"]'
        );
        if (input) {
            return input.value;
        }
        const match = document.cookie
            .split("; ")
            .find((row) => row.startsWith("csrftoken="));
        return match ? decodeURIComponent(match.split("=").slice(1).join("=")) : "";
    }

    function showError(message) {
        if (!errorBox) {
            return;
        }
        errorBox.textContent = message;
        errorBox.hidden = false;
    }

    button.addEventListener("click", async () => {
        if (errorBox) {
            errorBox.hidden = true;
            errorBox.textContent = "";
        }
        if (status) {
            status.textContent = "";
        }

        const requirement = requirementInput
            ? requirementInput.value.trim()
            : "";
        if (!requirement) {
            showError("请填写出题要求。");
            return;
        }

        if (
            (titleInput && titleInput.value.trim()) ||
            (contentInput && contentInput.value.trim())
        ) {
            if (!window.confirm("AI 出题将覆盖当前标题和题目内容，是否继续？")) {
                return;
            }
        }

        button.disabled = true;
        button.textContent = "生成中...";

        try {
            const response = await fetch(url, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCsrfToken(),
                },
                body: JSON.stringify({ requirement: requirement }),
            });

            let data = null;
            try {
                data = await response.json();
            } catch (error) {
                data = null;
            }

            if (!response.ok) {
                throw new Error(
                    (data && data.detail) ||
                        `AI 出题失败 (${response.status})`
                );
            }

            if (titleInput && data.title) {
                titleInput.value = data.title;
            }
            if (contentInput && data.content) {
                contentInput.value = data.content;
            }
            if (status) {
                status.textContent = "已生成，请检查后发布。";
            }
        } catch (error) {
            showError(error.message || "AI 出题失败，请稍后重试。");
        } finally {
            button.disabled = false;
            button.textContent = originalLabel;
        }
    });
})();
