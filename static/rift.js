/* Rift flare shown at the day-progress bar when the day is completed. */
(function () {
  "use strict";

  let stage = null;
  let riftEl = null;
  let openTimer = 0;
  let closeTimer = 0;

  function ensureStage() {
    if (!stage || !stage.isConnected) {
      stage = document.createElement("div");
      stage.className = "rift-stage";
      stage.setAttribute("aria-hidden", "true");
      document.body.appendChild(stage);
    }
    return stage;
  }

  function targetAnchor(anchor) {
    if (anchor && anchor.width > 40) {
      return {
        x: anchor.x,
        y: anchor.y,
        width: Math.min(anchor.width, window.innerWidth - 120),
      };
    }
    const w = window.innerWidth;
    const h = window.innerHeight;
    return { x: w * 0.68, y: Math.max(96, h * 0.24), width: Math.min(320, w * 0.36) };
  }

  function openRift(anchor) {
    closeRift();
    riftEl = document.createElement("span");
    riftEl.className = "rift-flare";
    riftEl.style.left = `${Math.round(anchor.x - anchor.width / 2)}px`;
    riftEl.style.top = `${Math.round(anchor.y - 15)}px`;
    riftEl.style.width = `${Math.round(anchor.width)}px`;
    riftEl.style.height = "30px";
    ensureStage().appendChild(riftEl);
    riftEl.animate(
      [
        { opacity: 0, transform: "scaleY(0.04) scaleX(0.72)" },
        { opacity: 1, transform: "scaleY(1.14) scaleX(1)", offset: 0.72 },
        { opacity: 1, transform: "scaleY(1) scaleX(1)" },
      ],
      { duration: 460, easing: "cubic-bezier(0.22, 1.16, 0.36, 1)", fill: "both" }
    );

    for (let i = 0; i < 5; i += 1) {
      const spark = document.createElement("span");
      spark.className = "rift-spark";
      spark.style.left = `${anchor.x - anchor.width / 2 + 12 + Math.random() * Math.max(8, anchor.width - 24)}px`;
      spark.style.top = `${anchor.y + (Math.random() - 0.5) * 16}px`;
      ensureStage().appendChild(spark);
      const dx = (Math.random() - 0.5) * 74;
      const dy = (Math.random() - 0.5) * 48;
      const sparkAnim = spark.animate(
        [
          { transform: "translate(-50%, -50%) scale(0.45)", opacity: 0.9 },
          { transform: `translate(calc(-50% + ${dx}px), calc(-50% + ${dy}px)) scale(0.1)`, opacity: 0 },
        ],
        { duration: 520 + Math.random() * 260, easing: "cubic-bezier(0.2, 0.7, 0.3, 1)", fill: "both" }
      );
      sparkAnim.onfinish = () => spark.remove();
    }
  }

  function closeRift() {
    clearTimeout(closeTimer);
    closeTimer = 0;
    const el = riftEl;
    riftEl = null;
    if (!el) return;
    const anim = el.animate(
      [
        { opacity: 1, transform: "scaleY(1) scaleX(1)" },
        { opacity: 0.9, transform: "scaleY(0.3) scaleX(1.04)", offset: 0.55 },
        { opacity: 0, transform: "scaleY(0.02) scaleX(0.8)" },
      ],
      { duration: 320, easing: "ease-in", fill: "both" }
    );
    anim.onfinish = () => el.remove();
  }

  function show(anchor) {
    clearTimeout(openTimer);
    clearTimeout(closeTimer);
    openTimer = 0;
    closeTimer = 0;
    const target = targetAnchor(anchor);
    openTimer = setTimeout(() => {
      openTimer = 0;
      openRift(target);
      window.Sfx?.play("pet-emerge");
      closeTimer = setTimeout(() => {
        closeTimer = 0;
        closeRift();
      }, 1500);
    }, 420);
  }

  function hide() {
    clearTimeout(openTimer);
    openTimer = 0;
    closeRift();
  }

  window.TaskDrawRift = { show, hide };
})();