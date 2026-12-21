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

    function markAccepted(acceptUrl) {
        if (!acceptUrl) {
            return;
        }
        fetch(acceptUrl, {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": getCsrfToken(),
            },
            body: "{}",
        }).catch(function () {});
    }

    function hasExistingContent() {
        return Boolean(contentInput && contentInput.value.trim());
    }

    const FOCUSABLE_SELECTOR = [
        "a[href]",
        "button:not([disabled])",
        "textarea:not([disabled])",
        "input:not([disabled])",
        "select:not([disabled])",
        "[tabindex]:not([tabindex='-1'])",
    ].join(",");

    function showGeneratedResult(result) {
        return new Promise((resolve) => {
            if (!confirmDialog) {
                resolve(true);
                return;
            }

            const previousFocus = document.activeElement;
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
            const inertedSiblings = [];
            let closed = false;

            if (previewContent) {
                previewContent.textContent = result.content || "";
            }
            if (description) {
                description.textContent = hasExistingContent()
                    ? "应用后将覆盖当前已填写的题目内容，是否继续？"
                    : "确认使用这份生成结果吗？";
            }

            function getFocusableElements() {
                return Array.from(
                    confirmDialog.querySelectorAll(FOCUSABLE_SELECTOR)
                ).filter(
                    (element) =>
                        !element.hidden && element.getClientRects().length > 0
                );
            }

            function setBackgroundInert(active) {
                if (active) {
                    let node = confirmDialog;
                    while (node && node !== document.body) {
                        const parent = node.parentElement;
                        if (!parent) {
                            break;
                        }
                        Array.from(parent.children).forEach((sibling) => {
                            if (sibling === node) {
                                return;
                            }
                            if (!sibling.inert) {
                                sibling.inert = true;
                                inertedSiblings.push(sibling);
                            }
                        });
                        node = parent;
                    }
                    return;
                }
                inertedSiblings.forEach((element) => {
                    element.inert = false;
                });
                inertedSiblings.length = 0;
            }

            function close(confirmed) {
                if (closed) {
                    return;
                }
                closed = true;
                confirmDialog.hidden = true;
                document.removeEventListener("keydown", onKeydown);
                document.removeEventListener("focusin", onFocusIn);
                setBackgroundInert(false);
                setTimeout(() => {
                    if (
                        previousFocus &&
                        typeof previousFocus.focus === "function" &&
                        document.contains(previousFocus)
                    ) {
                        previousFocus.focus();
                    }
                }, 0);
                resolve(confirmed);
            }

            function onKeydown(event) {
                if (event.key === "Escape") {
                    event.preventDefault();
                    close(false);
                    return;
                }
                if (event.key !== "Tab") {
                    return;
                }
                const focusable = getFocusableElements();
                if (!focusable.length) {
                    event.preventDefault();
                    if (dialogPanel) {
                        dialogPanel.focus();
                    }
                    return;
                }
                const first = focusable[0];
                const last = focusable[focusable.length - 1];
                const activeElement = document.activeElement;
                const focusInside = confirmDialog.contains(activeElement);

                if (event.shiftKey) {
                    if (!focusInside || activeElement === first) {
                        event.preventDefault();
                        last.focus();
                    }
                    return;
                }
                if (!focusInside || activeElement === last) {
                    event.preventDefault();
                    first.focus();
                }
            }

            function onFocusIn(event) {
                if (confirmDialog.contains(event.target)) {
                    return;
                }
                const focusable = getFocusableElements();
                if (focusable.length) {
                    focusable[0].focus();
                } else if (dialogPanel) {
                    dialogPanel.focus();
                }
            }

            cancelElements.forEach((element) => {
                element.onclick = () => close(false);
            });
            if (okButton) {
                okButton.onclick = () => close(true);
            }
            document.addEventListener("keydown", onKeydown);
            document.addEventListener("focusin", onFocusIn);

            setBackgroundInert(true);
            confirmDialog.hidden = false;
            if (okButton) {
                okButton.focus();
            } else if (dialogPanel) {
                dialogPanel.focus();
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

            markAccepted(data.accept_url);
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
