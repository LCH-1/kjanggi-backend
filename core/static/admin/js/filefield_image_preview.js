(function () {
  "use strict";

  var PREVIEW_CLASS = "admin-filefield-image-preview";
  var PREVIEW_INLINE_CLASS = "admin-filefield-image-preview--inline";
  var PREVIEW_MAIN_CLASS = "admin-filefield-image-preview--main";

  function isProbablyImageUrl(url) {
    if (!url) {
      return false;
    }
    var clean = String(url).split("?")[0].split("#")[0].toLowerCase();
    return (
      clean.endsWith(".png") ||
      clean.endsWith(".jpg") ||
      clean.endsWith(".jpeg") ||
      clean.endsWith(".gif") ||
      clean.endsWith(".webp") ||
      clean.endsWith(".bmp") ||
      clean.endsWith(".tif") ||
      clean.endsWith(".tiff") ||
      clean.endsWith(".avif")
    );
  }

  function isImageFile(file) {
    if (!file) {
      return false;
    }
    if (file.type && String(file.type).indexOf("image/") === 0) {
      return true;
    }
    return isProbablyImageUrl(file.name || "");
  }

  function getWrap(input) {
    if (!input || !input.closest) {
      return null;
    }
    return (
      input.closest(".file-upload") ||
      input.closest(".clearable-file-input") ||
      input.closest(".form-row") ||
      input.closest(".fieldBox") ||
      input.parentElement
    );
  }

  function isInlineContext(el) {
    if (!el || !el.closest) {
      return false;
    }
    return Boolean(
      el.closest(".inline-group") ||
        el.closest(".inline-related") ||
        el.closest(".inline-formset") ||
        el.closest(".grp-group") ||
        el.closest('[id$="-group"]')
    );
  }

  function applyContextClass(box, input) {
    if (!box || !box.classList) {
      return;
    }
    box.classList.remove(PREVIEW_INLINE_CLASS);
    box.classList.remove(PREVIEW_MAIN_CLASS);
    if (isInlineContext(input)) {
      box.classList.add(PREVIEW_INLINE_CLASS);
    } else {
      box.classList.add(PREVIEW_MAIN_CLASS);
    }
  }

  function getOrCreatePreviewEl(input) {
    var wrap = getWrap(input);
    if (!wrap) {
      return null;
    }

    var existing = wrap.querySelector("." + PREVIEW_CLASS);
    if (existing) {
      applyContextClass(existing, input);
      return existing;
    }

    var box = document.createElement("div");
    box.className = PREVIEW_CLASS;
    box.setAttribute("data-for", input.id || "");
    applyContextClass(box, input);

    var img = document.createElement("img");
    img.alt = "미리보기";
    img.loading = "lazy";
    box.appendChild(img);

    // input 뒤에 넣되, 가능한 경우 wrap 맨 아래에 둔다
    if (wrap === input.parentElement) {
      wrap.appendChild(box);
    } else {
      wrap.appendChild(box);
    }

    return box;
  }

  function setPreviewUrl(input, url) {
    var box = getOrCreatePreviewEl(input);
    if (!box) {
      return;
    }
    var img = box.querySelector("img");
    if (!img) {
      return;
    }

    if (!url) {
      box.style.display = "none";
      img.removeAttribute("src");
      return;
    }

    box.style.display = "";
    img.src = url;
  }

  function clearObjectUrl(input) {
    if (!input || !input.dataset) {
      return;
    }
    var prev = input.dataset.previewObjectUrl;
    if (prev) {
      try {
        URL.revokeObjectURL(prev);
      } catch (e) {
        // noop
      }
      delete input.dataset.previewObjectUrl;
    }
  }

  function previewFromSelectedFile(input) {
    var files = input.files || [];
    if (!files.length) {
      return false;
    }

    var file = files[0];
    if (!isImageFile(file)) {
      setPreviewUrl(input, "");
      return true;
    }

    clearObjectUrl(input);
    var objectUrl = URL.createObjectURL(file);
    input.dataset.previewObjectUrl = objectUrl;
    setPreviewUrl(input, objectUrl);
    return true;
  }

  function findCurrentFileUrl(input) {
    var wrap = getWrap(input);
    if (!wrap) {
      return "";
    }

    // 기본 ClearableFileInput: "현재: <a href=...>..."
    var link = wrap.querySelector(
      'a[href^="http"], a[href^="/"], a[href^="../"]'
    );
    if (link && link.getAttribute) {
      var href = link.getAttribute("href") || "";
      if (href) {
        return href;
      }
    }

    // s3 multipart 업로드 위젯(프로젝트 커스텀): .admin-multipart-s3upload__link
    var s3link = wrap.querySelector(".admin-multipart-s3upload__link");
    if (s3link && s3link.getAttribute) {
      return s3link.getAttribute("href") || "";
    }

    return "";
  }

  function initInput(input) {
    if (!input || input.type !== "file") {
      return;
    }

    // 선택된 파일이 있으면 우선 그걸로
    if (input.files && input.files.length) {
      previewFromSelectedFile(input);
      return;
    }

    // 기존 파일 링크가 이미지면 미리보기 표시
    var currentUrl = findCurrentFileUrl(input);
    if (currentUrl && isProbablyImageUrl(currentUrl)) {
      setPreviewUrl(input, currentUrl);
      return;
    }

    // 기본은 숨김
    setPreviewUrl(input, "");
  }

  function initAll(root) {
    var scope = root || document;
    var inputs = scope.querySelectorAll('input[type="file"]');
    for (var i = 0; i < inputs.length; i++) {
      initInput(inputs[i]);
    }
  }

  document.addEventListener("DOMContentLoaded", function () {
    initAll(document);
  });

  // 파일 선택 시 즉시 미리보기
  document.addEventListener("change", function (e) {
    var target = e.target;
    if (!target || target.tagName !== "INPUT") {
      return;
    }
    if (target.type !== "file") {
      return;
    }
    previewFromSelectedFile(target);
  });

  // "현재 파일 삭제" 체크 시 미리보기 제거
  document.addEventListener("change", function (e) {
    var target = e.target;
    if (!target || target.tagName !== "INPUT") {
      return;
    }
    if (target.type !== "checkbox") {
      return;
    }
    if (!target.name || String(target.name).indexOf("-clear") === -1) {
      return;
    }
    var wrap = getWrap(target);
    if (!wrap) {
      return;
    }
    var fileInput = wrap.querySelector('input[type="file"]');
    if (!fileInput) {
      return;
    }
    if (target.checked) {
      clearObjectUrl(fileInput);
      setPreviewUrl(fileInput, "");
    } else {
      initInput(fileInput);
    }
  });

  // 인라인 폼 동적 추가 시(기본 admin 이벤트)
  document.addEventListener("formset:added", function (e) {
    if (!e || !e.target) {
      return;
    }
    initAll(e.target);
  });
})();
