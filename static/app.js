"use strict";

const nav = document.querySelector(".nav");
const menuButton = document.querySelector(".mobile-menu");

if (nav && menuButton) {
  const closeMenu = () => {
    nav.classList.remove("is-open");
    menuButton.setAttribute("aria-expanded", "false");
    menuButton.textContent = "菜单";
  };

  menuButton.addEventListener("click", () => {
    const isOpen = nav.classList.toggle("is-open");
    menuButton.setAttribute("aria-expanded", String(isOpen));
    menuButton.textContent = isOpen ? "收起" : "菜单";
  });

  nav.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", closeMenu);
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      closeMenu();
      menuButton.focus();
    }
  });

  window.addEventListener("resize", () => {
    if (window.innerWidth > 860) closeMenu();
  });
}

document.querySelectorAll("form[data-confirm]").forEach((form) => {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});

const galleryMain = document.querySelector("#gallery-main");
const galleryThumbs = Array.from(document.querySelectorAll(".gallery-thumb"));

if (galleryMain && galleryThumbs.length) {
  galleryThumbs.forEach((thumb, index) => {
    thumb.classList.toggle("is-active", index === 0);
    thumb.addEventListener("click", () => {
      galleryMain.src = thumb.dataset.galleryImage;
      galleryMain.alt = thumb.querySelector("img")?.alt || "物品图片";
      galleryThumbs.forEach((item) => item.classList.remove("is-active"));
      thumb.classList.add("is-active");
    });
  });
}

document.querySelectorAll("textarea[data-maxlength]").forEach((textarea) => {
  const counter = document.createElement("small");
  counter.className = "char-count";
  const updateCounter = () => {
    counter.textContent = `${textarea.value.length} / ${textarea.dataset.maxlength}`;
  };
  textarea.insertAdjacentElement("afterend", counter);
  textarea.addEventListener("input", updateCounter);
  updateCounter();
});
