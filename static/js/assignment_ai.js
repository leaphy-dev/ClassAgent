(function () {
    const button = document.getElementById("ai-generate-button");
    if (!button) {
        return;
    }

    const requirementInput = document.getElementById("ai-requirement");
    const status = document.getElementById("ai-generate-status");
    const errorBox = document.getElementById("ai-generate-error");
    const titleInput = button.dataset.titleTarget
        ? document.getElementById(button.dataset.titleTarget)
        : null;
    const contentInput = document.getElementById(button.dataset.contentTarget);
    const url = button.dataset.aiGenerateUrl;
    const originalLabel = button.textContent;
    const confirmDialog = document.getElementById("ai-confirm-dialog");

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

    function hasExistingContent() {
        return Boolean(contentInput && contentInput.value.trim());
    }

    function showGeneratedResult(result) {
        return new Promise((resolve) => {
            if (!confirmDialog) {
                resolve(true);
                return;
            }

            const okButton = confirmDialog.querySelector(
                "[data-ai-confirm-ok]"
            );
            const cancelElements = confirmDialog.querySelectorAll(
                "[data-ai-confirm-cancel]"
            );
            const dialogPanel = confirmDialog.querySelector(
                ".ai-confirm__dialog"
            );
            const previewContent = document.getElementById(
                "ai-preview-content"
            );
            const description = document.getElementById("ai-confirm-desc");

            if (previewContent) {
                previewContent.textContent = result.content || "";
            }
            if (description) {
                description.textContent = hasExistingContent()
                    ? "应用后将覆盖当前已填写的题目内容，是否继续？"
                    : "确认使用这份生成结果吗？";
            }

            function close(confirmed) {
                confirmDialog.hidden = true;
                document.removeEventListener("keydown", onKeydown);
                resolve(confirmed);
            }

            function onKeydown(event) {
                if (event.key === "Escape") {
                    close(false);
                }
            }

            cancelElements.forEach((element) => {
                element.onclick = () => close(false);
            });
            okButton.onclick = () => close(true);
            document.addEventListener("keydown", onKeydown);

            confirmDialog.hidden = false;
            if (dialogPanel) {
                dialogPanel.focus();
            }
            if (okButton) {
                okButton.focus();
            }
        });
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

        button.disabled = true;
        button.textContent = "生成中...";

        try {
            const response = await fetch(url, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": getCsrfToken(),
                },
                body: JSON.stringify({
                    title: titleInput ? titleInput.value.trim() : "",
                    requirement: requirement,
                }),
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

            const confirmed = await showGeneratedResult(data);
            if (!confirmed) {
                if (status) {
                    status.textContent = "已取消使用生成结果。";
                }
                return;
            }

            if (contentInput && data.content) {
                contentInput.value = data.content;
            }
            if (status) {
                status.textContent = "已应用生成结果，请检查后发布。";
            }
        } catch (error) {
            showError(error.message || "AI 出题失败，请稍后重试。");
        } finally {
            button.disabled = false;
            button.textContent = originalLabel;
        }
    });
})();
