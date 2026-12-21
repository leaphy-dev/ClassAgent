(function () {
    const button = document.getElementById("ai-grade-button");
    if (!button) {
        return;
    }

    const requirementInput = document.getElementById("ai-grade-requirement");
    const status = document.getElementById("ai-grade-status");
    const errorBox = document.getElementById("ai-grade-error");
    const scoreInput = document.getElementById(
        button.dataset.scoreTarget || "id_score"
    );
    const feedbackInput = document.getElementById(
        button.dataset.feedbackTarget || "id_feedback"
    );
    const url = button.dataset.aiGradeUrl;
    const originalLabel = button.textContent;
    const resultBox = document.getElementById("ai-grade-result");
    const resultScore = document.getElementById("ai-grade-result-score");
    const resultFeedback = document.getElementById("ai-grade-result-feedback");
    const applyButton = document.getElementById("ai-grade-apply-button");

    let latestSuggestion = null;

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

    function hideError() {
        if (errorBox) {
            errorBox.hidden = true;
            errorBox.textContent = "";
        }
    }

    function hideSuggestion() {
        latestSuggestion = null;
        if (resultBox) {
            resultBox.hidden = true;
        }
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

    function showSuggestion(data) {
        latestSuggestion = {
            score: data.score || "",
            feedback: data.feedback || "",
            accept_url: data.accept_url || "",
            accepted: false,
        };
        if (resultScore) {
            resultScore.textContent = latestSuggestion.score;
        }
        if (resultFeedback) {
            resultFeedback.textContent = latestSuggestion.feedback || "暂无评语";
        }
        if (resultBox) {
            resultBox.hidden = false;
        }
    }

    if (applyButton) {
        applyButton.addEventListener("click", () => {
            if (!latestSuggestion) {
                return;
            }
            if (!latestSuggestion.accepted) {
                latestSuggestion.accepted = true;
                markAccepted(latestSuggestion.accept_url);
            }
            if (scoreInput) {
                scoreInput.value = latestSuggestion.score;
            }
            if (feedbackInput) {
                feedbackInput.value = latestSuggestion.feedback;
            }
            if (status) {
                status.textContent =
                    "已填入来自AI的批改，请确认后保存批改。";
            }
        });
    }

    button.addEventListener("click", async () => {
        hideError();
        if (status) {
            status.textContent = "";
        }
        hideSuggestion();

        const requirement = requirementInput
            ? requirementInput.value.trim()
            : "";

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
                        `AI 批改失败 (${response.status})`
                );
            }

            showSuggestion(data);
            if (status) {
                status.textContent =
                    "已生成 AI 批改建议，可点击「填入来自AI的批改」。";
            }
        } catch (error) {
            showError(error.message || "AI 批改失败，请稍后重试。");
        } finally {
            button.disabled = false;
            button.textContent = originalLabel;
        }
    });
})();
