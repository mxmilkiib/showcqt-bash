(() => {
  "use strict";

  const fonts = [
    {
      body: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      display: 'system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      tracking: "-0.045em"
    },
    {
      body: '"Avenir Next", Avenir, "Segoe UI", system-ui, sans-serif',
      display: 'Futura, "Century Gothic", "Avenir Next", system-ui, sans-serif',
      tracking: "-0.03em"
    },
    {
      body: '"Helvetica Neue", Helvetica, Arial, sans-serif',
      display: '"Helvetica Neue", Helvetica, Arial, sans-serif',
      tracking: "-0.052em"
    },
    {
      body: 'Verdana, Geneva, sans-serif',
      display: '"Trebuchet MS", Verdana, sans-serif',
      tracking: "-0.024em"
    },
    {
      body: '"Segoe UI", Roboto, system-ui, sans-serif',
      display: 'Georgia, "Iowan Old Style", "Times New Roman", serif',
      tracking: "-0.014em"
    },
    {
      body: 'Ubuntu, Cantarell, "Segoe UI", system-ui, sans-serif',
      display: 'Ubuntu, Cantarell, "Segoe UI", system-ui, sans-serif',
      tracking: "-0.034em"
    }
  ];

  const font = fonts[Math.floor(Math.random() * fonts.length)];
  const root = document.documentElement;
  root.style.setProperty("--font-body", font.body);
  root.style.setProperty("--font-display", font.display);
  root.style.setProperty("--heading-tracking", font.tracking);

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
  if (reducedMotion) {
    for (const video of document.querySelectorAll("video[autoplay]")) {
      video.pause();
      video.removeAttribute("autoplay");
    }
  } else {
    window.setInterval(() => {
      let next = index;
      while (next === index) next = Math.floor(Math.random() * shots.length);
      index = next;
      show();
    }, 7000);
  }
})();
