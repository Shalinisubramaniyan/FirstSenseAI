/**
 * FirstSense AI - Interactive First-Aid Guidance Handler
 */

document.addEventListener("DOMContentLoaded", function () {
    const userMessageInput = document.getElementById("userMessage");
    const submitBtn = document.getElementById("submitBtn");
    const loadingIndicator = document.getElementById("loadingIndicator");
    const responseContainer = document.getElementById("responseContainer");
    const responseContent = document.getElementById("responseContent");
    const copyBtn = document.getElementById("copyBtn");
    const promptChips = document.querySelectorAll(".prompt-chip");

    let currentRawResponse = "";

    // Quick prompt chip click listener
    promptChips.forEach(function (chip) {
        chip.addEventListener("click", function () {
            const promptText = chip.getAttribute("data-prompt") || chip.innerText;
            userMessageInput.value = promptText;
            userMessageInput.focus();
        });
    });

    // Support Ctrl+Enter / Cmd+Enter to submit
    userMessageInput.addEventListener("keydown", function (e) {
        if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
            e.preventDefault();
            sendConsultation();
        }
    });

    // Main submit button click
    if (submitBtn) {
        submitBtn.addEventListener("click", function () {
            sendConsultation();
        });
    }

    // Copy response button
    if (copyBtn) {
        copyBtn.addEventListener("click", function () {
            const textToCopy = currentRawResponse || (responseContent ? responseContent.innerText : "");
            if (!textToCopy) return;

            navigator.clipboard.writeText(textToCopy).then(function () {
                const originalHtml = copyBtn.innerHTML;
                copyBtn.innerHTML = "✓ Copied!";
                setTimeout(function () {
                    copyBtn.innerHTML = originalHtml;
                }, 2000);
            }).catch(function () {
                alert("Failed to copy text to clipboard.");
            });
        });
    }

    /**
     * Escapes HTML special characters.
     */
    function escapeHtml(text) {
        const div = document.createElement("div");
        div.innerText = text;
        return div.innerHTML;
    }

    /**
     * Formats basic markdown elements like **bold** and bullet lines.
     */
    function formatMarkdown(text) {
        if (!text) return "";
        let safe = escapeHtml(text);
        // Replace **bold** with <strong>bold</strong>
        safe = safe.replace(/\*\*(.*?)\*\*/g, "<strong>$1</strong>");
        return safe;
    }

    /**
     * Parses the 7 structured sections from Gemini AI into clear, visual cards.
     */
    function renderStructuredGuidance(rawText) {
        if (!rawText) return "";

        // If it's an alert or notice message
        if (rawText.startsWith("⚠️")) {
            return `<div class="alert alert-warning" style="white-space: pre-line; line-height: 1.6;">${escapeHtml(rawText)}</div>`;
        }

        const sections = [
            {
                key: "concern",
                title: "Possible Concern",
                icon: "🩺",
                cls: "section-card-concern",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}(Possible Concern|Possible Condition)\*{0,2}:?\s*([\s\S]*?)(?=(?:\n(?:\d+\.\s*)?\*{0,2}(?:Description|Immediate First Aid|What to Avoid|Severity|When to Seek Medical Help|Emergency Warning)\*{0,2}:?|$))/i
            },
            {
                key: "description",
                title: "Description",
                icon: "📝",
                cls: "section-card-description",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}Description\*{0,2}:?\s*([\s\S]*?)(?=(?:\n(?:\d+\.\s*)?\*{0,2}(?:Immediate First Aid|What to Avoid|Severity|When to Seek Medical Help|Emergency Warning)\*{0,2}:?|$))/i
            },
            {
                key: "firstaid",
                title: "Immediate First Aid",
                icon: "🩹",
                cls: "section-card-firstaid",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}(?:Immediate First Aid|First Aid)\*{0,2}:?\s*([\s\S]*?)(?=(?:\n(?:\d+\.\s*)?\*{0,2}(?:What to Avoid|Severity|When to Seek Medical Help|Emergency Warning)\*{0,2}:?|$))/i
            },
            {
                key: "avoid",
                title: "What to Avoid",
                icon: "🚫",
                cls: "section-card-avoid",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}(?:What to Avoid|Avoid)\*{0,2}:?\s*([\s\S]*?)(?=(?:\n(?:\d+\.\s*)?\*{0,2}(?:Severity|When to Seek Medical Help|Emergency Warning)\*{0,2}:?|$))/i
            },
            {
                key: "severity",
                title: "Severity",
                icon: "📊",
                cls: "section-card-severity",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}Severity\*{0,2}:?\s*([\s\S]*?)(?=(?:\n(?:\d+\.\s*)?\*{0,2}(?:When to Seek Medical Help|Emergency Warning)\*{0,2}:?|$))/i
            },
            {
                key: "medical",
                title: "When to Seek Medical Help",
                icon: "🏥",
                cls: "section-card-medical",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}(?:When to Seek Medical Help|Medical Help|Recommendation)\*{0,2}:?\s*([\s\S]*?)(?=(?:\n(?:\d+\.\s*)?\*{0,2}(?:Emergency Warning|Emergency)\*{0,2}:?|$))/i
            },
            {
                key: "emergency",
                title: "Emergency Warning",
                icon: "🚨",
                cls: "section-card-emergency",
                regex: /(?:^|\n)(?:\d+\.\s*)?\*{0,2}(?:Emergency Warning|Emergency)\*{0,2}:?\s*([\s\S]*?)$/i
            }
        ];

        let matchedCount = 0;
        let cardsHtml = '<div class="guidance-sections-wrapper">';

        sections.forEach(function (sec) {
            const match = rawText.match(sec.regex);
            if (match && match[2] && match[2].trim()) {
                matchedCount++;
                const bodyText = formatMarkdown(match[2].trim());
                cardsHtml += `
                    <div class="section-card ${sec.cls}">
                        <div class="section-title">
                            <span>${sec.icon}</span>
                            <span>${sec.title}</span>
                        </div>
                        <div class="section-body">${bodyText}</div>
                    </div>
                `;
            }
        });

        cardsHtml += "</div>";

        // If at least 3 standard sections matched, render card view
        if (matchedCount >= 3) {
            return cardsHtml;
        }

        // Fallback to preserved pre-line formatting
        return `<div style="white-space: pre-line; line-height: 1.7;">${formatMarkdown(rawText)}</div>`;
    }

    /**
     * Sends user query to Flask backend via AJAX and renders the Gemini AI response.
     */
    async function sendConsultation() {
        const query = userMessageInput.value.trim();

        if (!query) {
            alert("Please describe your injury, symptoms, or emergency situation first.");
            userMessageInput.focus();
            return;
        }

        // Set UI loading state
        submitBtn.disabled = true;
        userMessageInput.disabled = true;
        loadingIndicator.style.display = "flex";
        responseContainer.style.display = "none";

        try {
            const res = await fetch("/api/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({ message: query })
            });

            const data = await res.json();

            if (res.ok && data.status === "success") {
                currentRawResponse = data.response;
                responseContent.innerHTML = renderStructuredGuidance(data.response);
                responseContainer.style.display = "block";

                // Smooth scroll to response
                responseContainer.scrollIntoView({ behavior: "smooth", block: "nearest" });
            } else {
                const errorMsg = data.message || "An error occurred while fetching AI guidance. Please try again.";
                currentRawResponse = errorMsg;
                responseContent.innerHTML = `<div class="alert alert-warning">⚠️ ${escapeHtml(errorMsg)}</div>`;
                responseContainer.style.display = "block";
            }
        } catch (error) {
            console.error("Network or parsing error:", error);
            responseContent.innerHTML = `<div class="alert alert-error">⚠️ Network connection error. Please check your internet connection and try again.</div>`;
            responseContainer.style.display = "block";
        } finally {
            // Restore UI state
            submitBtn.disabled = false;
            userMessageInput.disabled = false;
            loadingIndicator.style.display = "none";
        }
    }
});
