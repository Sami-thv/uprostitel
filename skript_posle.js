    const sourceText = document.getElementById("sourceText");
    const resultBox = document.getElementById("resultBox");
    const fileInput = document.getElementById("fileInput");
    const fileName = document.getElementById("fileName");
    const dropzone = document.getElementById("dropzone");
    const simplifyButton = document.getElementById("simplifyButton");
    const copyButton = document.getElementById("copyButton");
    const downloadButton = document.getElementById("downloadButton");
    const stateButtons = document.querySelectorAll("[data-state]");

    const demoResult =
      "Пример упрощённого текста\n\n" +
      "Прочитайте документ внимательно. В нём указаны основные условия, " +
      "сроки и обязанности сторон. Перед тем как согласиться, проверьте все " +
      "важные пункты и задайте вопросы, если что-то непонятно.";

    function setResult(text, label = "") {
      resultBox.replaceChildren();

      if (label) {
        const badge = document.createElement("span");
        badge.className = "demo-label";
        badge.textContent = label;
        resultBox.appendChild(badge);
      }

      const content = document.createElement("div");
      content.textContent = text;
      resultBox.appendChild(content);

      const hasText = Boolean(text.trim());
      copyButton.disabled = !hasText;
      downloadButton.disabled = !hasText;
    }

    function showEmpty() {
      resultBox.innerHTML =
        '<div class="placeholder">' +
          '<span class="placeholder-icon" aria-hidden="true">✨</span>' +
          '<span>Здесь появится упрощённый текст</span>' +
        '</div>';
      copyButton.disabled = true;
      downloadButton.disabled = true;
    }

    function showLoading() {
      resultBox.innerHTML =
        '<div class="loading-view">' +
          '<span class="spinner" aria-hidden="true"></span>' +
          '<strong>Обрабатываю... 5-10 секунд</strong>' +
        '</div>';
      copyButton.disabled = true;
      downloadButton.disabled = true;
    }

    function showState(state) {
      stateButtons.forEach(button => {
        button.setAttribute("aria-pressed", String(button.dataset.state === state));
      });

      if (state === "empty") showEmpty();
      if (state === "loading") showLoading();
      if (state === "result") setResult(demoResult, "Демо-пример");
    }

    stateButtons.forEach(button => {
      button.addEventListener("click", () => showState(button.dataset.state));
    });

    simplifyButton.addEventListener("click", () => {
      const text = sourceText.value.trim();

      if (!text && !fileInput.files.length) {
        sourceText.focus();
        sourceText.setCustomValidity("Вставьте текст или выберите файл.");
        sourceText.reportValidity();
        sourceText.addEventListener("input", () => sourceText.setCustomValidity(""), { once: true });
        return;
      }

      simplifyButton.disabled = true;
      simplifyButton.textContent = "⏳ Обрабатываю...";
      showState("loading");

      // Демо-задержка показывает состояние загрузки.
      // Здесь следует заменить код вызовом API, который упрощает документ.
      window.setTimeout(() => {
        showState("result");
        simplifyButton.disabled = false;
        simplifyButton.textContent = "✨ Упростить";
      }, 1800);
    });

    fileInput.addEventListener("change", () => {
      const file = fileInput.files[0];
      if (!file) return;

      fileName.textContent = file.name;

      if (file.name.toLowerCase().endsWith(".txt")) {
        const reader = new FileReader();
        reader.onload = () => {
          sourceText.value = String(reader.result || "");
        };
        reader.readAsText(file);
      }
    });

    ["dragenter", "dragover"].forEach(eventName => {
      dropzone.addEventListener(eventName, event => {
        event.preventDefault();
        dropzone.classList.add("dragover");
      });
    });

    ["dragleave", "drop"].forEach(eventName => {
      dropzone.addEventListener(eventName, event => {
        event.preventDefault();
        dropzone.classList.remove("dragover");
      });
    });

    dropzone.addEventListener("drop", event => {
      const file = event.dataTransfer.files[0];
      if (!file) return;

      const transfer = new DataTransfer();
      transfer.items.add(file);
      fileInput.files = transfer.files;
      fileInput.dispatchEvent(new Event("change"));
    });

    copyButton.addEventListener("click", async () => {
      const text = resultBox.innerText.replace(/^Демо-пример\s*/u, "").trim();
      try {
        await navigator.clipboard.writeText(text);
        copyButton.textContent = "✓ Скопировано";
        window.setTimeout(() => copyButton.textContent = "📋 Копировать", 1500);
      } catch {
        copyButton.textContent = "Не удалось скопировать";
      }
    });

    downloadButton.addEventListener("click", () => {
      const text = resultBox.innerText.replace(/^Демо-пример\s*/u, "").trim();
      const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "uproshchenny-text.txt";
      link.click();
      URL.revokeObjectURL(url);
    });
