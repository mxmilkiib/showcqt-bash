(() => {
  "use strict";

  const image = document.getElementById("hero-image");
  const caption = document.getElementById("hero-caption");
  if (!image || !caption) return;

  const shots = [
    {
      src: "screenshots/waterfall.png",
      alt: "Centred waterfall visualisation with a musical note strip and descending stereo history",
      caption: "Waterfall: white for common stereo energy, orange for left-only energy and blue for right-only energy."
    },
    {
      src: "screenshots/phosphor.png",
      alt: "Phosphor waterfall with luminous spectral contours and reactive musical notes",
      caption: "Phosphor: spectral contours, bloom, short trails, reactive notes and fading stereo history."
    },
    {
      src: "screenshots/waterfall-detail.png",
      alt: "Detailed centred waterfall with narrow low-frequency spectral peaks",
      caption: "Waterfall detail: longer bass analysis, narrower peaks and denser frequency sampling."
    },
    {
      src: "screenshots/garage.png",
      alt: "Mirrored cyan and blue bar spectrum over dark sleeve-style artwork with track titles",
      caption: "Garage bar: mirrored split spectra, tide colours, generated artwork and track titles."
    }
  ];

  for (const shot of shots) {
    const preload = new Image();
    preload.src = shot.src;
  }

  let index = Math.floor(Math.random() * shots.length);
  const show = () => {
    const shot = shots[index];
    image.src = shot.src;
    image.alt = shot.alt;
    caption.textContent = shot.caption;
  };
  show();

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!reducedMotion) {
    window.setInterval(() => {
      let next = index;
      while (next === index) next = Math.floor(Math.random() * shots.length);
      index = next;
      show();
    }, 7000);

    const videos = document.querySelectorAll("video[data-autoplay]");
    if ("IntersectionObserver" in window) {
      const observer = new IntersectionObserver(entries => {
        for (const entry of entries) {
          if (entry.isIntersecting) {
            entry.target.play().catch(() => {});
          } else {
            entry.target.pause();
          }
        }
      }, {rootMargin: "120px", threshold: 0.2});
      for (const video of videos) observer.observe(video);
    } else {
      for (const video of videos) video.play().catch(() => {});
    }
  }
})();
