(() => {
  const storageKey = "bn-language";
  const buttons = Array.from(document.querySelectorAll("[data-language]"));
  const english = document.getElementById("articleEnglish");
  const hinglish = document.getElementById("articleHinglish");
  if (!english || !hinglish || !buttons.length) return;

  function setLanguage(language) {
    const selected = language === "hi-Latn" ? "hi-Latn" : "en";
    const showHinglish = selected === "hi-Latn";
    english.hidden = showHinglish;
    hinglish.hidden = !showHinglish;
    document.documentElement.lang = selected;
    buttons.forEach(button => {
      button.setAttribute("aria-pressed", String(button.dataset.language === selected));
    });
    try {
      localStorage.setItem(storageKey, selected);
    } catch (error) {
      console.warn("Could not save article language preference.", error);
    }
  }

  buttons.forEach(button => {
    button.addEventListener("click", () => setLanguage(button.dataset.language));
  });

  let savedLanguage = "en";
  try {
    savedLanguage = localStorage.getItem(storageKey) === "hi-Latn" ? "hi-Latn" : "en";
  } catch (error) {
    console.warn("Could not read article language preference.", error);
  }
  setLanguage(savedLanguage);
})();
