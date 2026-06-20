// Config
const API_BASE = "/api";

// State
let currentLanguage = "fr"; // 'fr', 'ar', 'darija'
let chatHistory = [];
let selectedImageFile = null;

// DOM Elements
const citySelect = document.getElementById("city-select");
const weatherCard = document.getElementById("weather-card");
const weatherCity = document.getElementById("weather-city");
const weatherCondition = document.getElementById("weather-condition");
const weatherTemp = document.getElementById("weather-temp");
const weatherHumidity = document.getElementById("weather-humidity");
const weatherWind = document.getElementById("weather-wind");
const weatherAdviceList = document.getElementById("weather-advice-list");

const chatForm = document.getElementById("chat-form");
const chatInput = document.getElementById("chat-input");
const chatMessages = document.getElementById("chat-messages");
const imageUpload = document.getElementById("image-upload");
const imagePreviewContainer = document.getElementById("image-preview-container");
const imagePreview = document.getElementById("image-preview");
const cancelImageBtn = document.getElementById("cancel-image-btn");

const voiceBtn = document.getElementById("voice-btn");
const langBtns = document.querySelectorAll(".lang-btn");
const suggestBtns = document.querySelectorAll(".suggest-btn");
const toast = document.getElementById("toast");

// Initialize
document.addEventListener("DOMContentLoaded", () => {
    loadWeather(citySelect.value);
    
    // Listeners
    citySelect.addEventListener("change", (e) => loadWeather(e.target.value));
    
    // Image Handling
    imageUpload.addEventListener("change", handleImageSelect);
    cancelImageBtn.addEventListener("click", cancelSelectedImage);
    
    // Form Submit
    chatForm.addEventListener("submit", handleChatSubmit);
    
    // Suggestion Chips
    suggestBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            chatInput.value = btn.textContent.replace(/[🌿🫒🍊🛡️]/g, "").trim();
            chatInput.focus();
        });
    });
    
    // Language buttons
    langBtns.forEach(btn => {
        btn.addEventListener("click", () => {
            langBtns.forEach(b => b.classList.remove("active"));
            btn.classList.add("active");
            currentLanguage = btn.dataset.lang;
            showToast(`Langue changée : ${btn.textContent}`);
            
            // Adapter le placeholder
            if (currentLanguage === "ar" || currentLanguage === "darija") {
                chatInput.placeholder = "اسأل مستشارك الفلاحي الذكي...";
                chatInput.style.direction = "rtl";
            } else {
                chatInput.placeholder = "Posez votre question sur l'agriculture marocaine...";
                chatInput.style.direction = "ltr";
            }
        });
    });
    
    // Voice Recognition (Speech to Text)
    initVoiceRecognition();
});

// Load weather and agro advice
async function loadWeather(cityKey) {
    weatherCard.classList.add("loading");
    weatherAdviceList.innerHTML = `<div class="empty-advice"><i class="fa-solid fa-spinner fa-spin"></i> Chargement...</div>`;
    
    try {
        const response = await fetch(`${API_BASE}/weather?city=${cityKey}`);
        if (!response.ok) throw new Error("Erreur serveur météo");
        const data = await response.json();
        
        // Render weather
        weatherCity.textContent = data.city_name;
        weatherCondition.textContent = data.condition;
        weatherTemp.textContent = data.temp;
        weatherHumidity.textContent = data.humidity;
        weatherWind.textContent = data.wind_speed;
        
        // Render advice
        weatherAdviceList.innerHTML = "";
        if (data.advice && data.advice.length > 0) {
            data.advice.forEach(adv => {
                const item = document.createElement("div");
                item.className = "advice-item";
                item.innerHTML = adv;
                weatherAdviceList.appendChild(item);
            });
        } else {
            weatherAdviceList.innerHTML = `<p class="empty-advice">Aucun conseil particulier pour aujourd'hui.</p>`;
        }
    } catch (err) {
        console.error("Impossible de récupérer la météo :", err);
        weatherAdviceList.innerHTML = `<p class="empty-advice text-danger">⚠️ Échec du chargement de la météo.</p>`;
    } finally {
        weatherCard.classList.remove("loading");
    }
}

// Handle Image Selection
function handleImageSelect(e) {
    const file = e.target.files[0];
    if (!file) return;
    
    if (!file.type.startsWith("image/")) {
        showToast("Erreur : Le fichier doit être une image !");
        return;
    }
    
    selectedImageFile = file;
    const reader = new FileReader();
    reader.onload = (event) => {
        imagePreview.src = event.target.result;
        imagePreviewContainer.classList.remove("hidden");
    };
    reader.readAsDataURL(file);
}

function cancelSelectedImage() {
    selectedImageFile = null;
    imageUpload.value = "";
    imagePreview.src = "";
    imagePreviewContainer.classList.add("hidden");
}

// Simple Markdown Parser
function parseMarkdown(text) {
    // Escaping HTML to avoid XSS
    let html = text
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
        
    // Headers
    html = html.replace(/^### (.*$)/gim, '<h3>$1</h3>');
    html = html.replace(/^## (.*$)/gim, '<h2>$1</h2>');
    html = html.replace(/^# (.*$)/gim, '<h1>$1</h1>');
    
    // Bold
    html = html.replace(/\*\*(.*?)\*\*/gim, '<strong>$1</strong>');
    
    // Unordered lists
    html = html.replace(/^\s*-\s+(.*$)/gim, '<li>$1</li>');
    // Wrap lists
    html = html.replace(/(<li>.*<\/li>)/gim, '<ul>$1</ul>');
    // Fix multiple consecutive uls
    html = html.replace(/<\/ul>\s*<ul>/gim, '');
    
    // Line breaks
    html = html.replace(/\n/gim, '<br>');
    
    return html;
}

// Submit Chat Question
async function handleChatSubmit(e) {
    e.preventDefault();
    const text = chatInput.value.trim();
    
    if (!text && !selectedImageFile) return;
    
    // S'assurer que le formulaire ne s'envoie pas à blanc
    chatInput.value = "";
    
    // Render user message bubble
    let userMsgHTML = text;
    if (selectedImageFile) {
        // Ajouter un thumbnail dans le message de l'utilisateur
        userMsgHTML = `
            <div class="user-upload-msg">
                <img src="${imagePreview.src}" class="msg-uploaded-img" style="max-width:180px; border-radius:8px; margin-bottom:8px; display:block;">
                <span>${text || "Analyse de l'image de la plante..."}</span>
            </div>
        `;
    }
    appendMessage("user", userMsgHTML);
    
    // Save image ref and reset preview block immediately
    const imageToSubmit = selectedImageFile;
    cancelSelectedImage();
    
    // Loader placeholder
    const loaderId = appendMessage("model", `<i class="fa-solid fa-circle-notch fa-spin"></i> Fellah-AI réfléchit...`);
    
    try {
        let responseText = "";
        
        if (imageToSubmit) {
            // Multipart payload for Multimodal Vision
            const formData = new FormData();
            formData.append("file", imageToSubmit);
            if (text) {
                formData.append("prompt", text);
            }
            // Ajouter la langue dans le prompt d'assistance
            formData.append("prompt", `${text || "Diagnostique cette plante"}. Réponds en langue : ${currentLanguage === "ar" ? "Arabe Standard" : currentLanguage === "darija" ? "Darija marocain" : "Français"}`);

            const response = await fetch(`${API_BASE}/chat/vision`, {
                method: "POST",
                body: formData
            });
            if (!response.ok) throw new Error("Erreur serveur lors de l'analyse d'image");
            const data = await response.json();
            responseText = data.response;
        } else {
            // RAG Text Chat
            // Prompt adapté à la langue demandée
            let finalQuestion = text;
            if (currentLanguage === "ar") {
                finalQuestion += " (Réponds impérativement en Arabe standard)";
            } else if (currentLanguage === "darija") {
                finalQuestion += " (Réponds impérativement en Darija marocain)";
            }
            
            const payload = {
                question: finalQuestion,
                history: chatHistory.slice(-6) // Garder les 6 derniers messages pour le contexte
            };
            
            const response = await fetch(`${API_BASE}/chat`, {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            if (!response.ok) throw new Error("Erreur serveur chat");
            const data = await response.json();
            responseText = data.response;
        }
        
        // Update history
        chatHistory.push({ role: "user", content: text || "Analyse d'image" });
        chatHistory.push({ role: "model", content: responseText });
        
        // Render actual response inside loader bubble
        const loaderBubble = document.getElementById(loaderId);
        if (loaderBubble) {
            const cleanTextHTML = parseMarkdown(responseText);
            
            // Add custom Actions: Speak Out Loud
            const speakerIcon = `<button class="speech-btn" title="Écouter la réponse"><i class="fa-solid fa-volume-high"></i> Lire</button>`;
            
            loaderBubble.querySelector(".message-content").innerHTML = `
                ${cleanTextHTML}
                <div class="msg-actions" style="margin-top: 10px; display: flex; gap: 8px;">
                    ${speakerIcon}
                </div>
            `;
            
            // Add speak listener
            const speechBtn = loaderBubble.querySelector(".speech-btn");
            speechBtn.addEventListener("click", () => speakText(responseText));
        }
        
    } catch (err) {
        console.error(err);
        const loaderBubble = document.getElementById(loaderId);
        if (loaderBubble) {
            loaderBubble.querySelector(".message-content").innerHTML = `⚠️ Erreur : Impossible de contacter l'assistant Fellah-AI. Veuillez vérifier que le serveur FastAPI est bien démarré.`;
        }
    }
}

// Append message bubbles to chat
function appendMessage(role, htmlContent) {
    const msgId = `msg-${Date.now()}`;
    const messageDiv = document.createElement("div");
    messageDiv.className = `message ${role}-message`;
    messageDiv.id = msgId;
    
    const avatarIcon = role === "user" ? "fa-user" : "fa-robot";
    
    messageDiv.innerHTML = `
        <div class="avatar"><i class="fa-solid ${avatarIcon}"></i></div>
        <div class="message-content">${htmlContent}</div>
    `;
    
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return msgId;
}

// Speech Synthesis (Text to Speech)
function speakText(text) {
    // Nettoyer le markdown simple pour la lecture audio
    const speechText = text.replace(/[*#_\-`]/g, "");
    
    if ("speechSynthesis" in window) {
        // Stopper toute lecture en cours
        window.speechSynthesis.cancel();
        
        const utterance = new SpeechSynthesisUtterance(speechText);
        
        // Détecter et adapter la langue pour la synthèse
        if (currentLanguage === "ar" || currentLanguage === "darija") {
            utterance.lang = "ar-XA"; // Arabe
        } else {
            utterance.lang = "fr-FR"; // Français
        }
        
        window.speechSynthesis.speak(utterance);
    } else {
        showToast("Synthèse vocale non supportée par votre navigateur.");
    }
}

// Dictée Vocale (Speech to Text)
function initVoiceRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        voiceBtn.style.opacity = "0.5";
        voiceBtn.title = "Reconnaissance vocale non disponible";
        return;
    }
    
    const recognition = new SpeechRecognition();
    recognition.continuous = false;
    recognition.interimResults = false;
    
    recognition.onstart = () => {
        voiceBtn.innerHTML = `<i class="fa-solid fa-microphone-lines fa-bounce" style="color:var(--accent)"></i>`;
        showToast("Fellah-AI vous écoute...");
    };
    
    recognition.onerror = (e) => {
        console.error("Speech Recognition error", e);
        voiceBtn.innerHTML = `<i class="fa-solid fa-microphone"></i>`;
    };
    
    recognition.onend = () => {
        voiceBtn.innerHTML = `<i class="fa-solid fa-microphone"></i>`;
    };
    
    recognition.onresult = (event) => {
        const resultText = event.results[0][0].transcript;
        chatInput.value = resultText;
        chatInput.focus();
    };
    
    voiceBtn.addEventListener("click", () => {
        // Configurer la langue selon le choix utilisateur
        recognition.lang = (currentLanguage === "ar" || currentLanguage === "darija") ? "ar-MA" : "fr-FR";
        recognition.start();
    });
}

// Toast notification helper
function showToast(message) {
    toast.textContent = message;
    toast.classList.remove("hidden");
    toast.style.opacity = 1;
    
    setTimeout(() => {
        toast.style.opacity = 0;
        setTimeout(() => toast.classList.add("hidden"), 300);
    }, 2500);
}
