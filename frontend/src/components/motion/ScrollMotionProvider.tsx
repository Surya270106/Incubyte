import { useEffect } from "react";

export function ScrollMotionProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  useEffect(() => {
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const finePointer = window.matchMedia("(pointer: fine)");
    const desktopWidth = window.matchMedia("(min-width: 768px)");
    let destroyScroll: (() => void) | undefined;
    let active = true;
    let loading = false;
    let generation = 0;

    function stopSmoothScroll() {
      generation += 1;
      loading = false;
      destroyScroll?.();
      destroyScroll = undefined;
    }

    async function startSmoothScroll() {
      if (destroyScroll || loading) return;
      loading = true;
      const request = ++generation;
      try {
        const [lenisModule, gsapModule, scrollTriggerModule] =
          await Promise.all([
            import("lenis"),
            import("gsap"),
            import("gsap/ScrollTrigger"),
          ]);
        if (
          !active ||
          request !== generation ||
          reducedMotion.matches ||
          !finePointer.matches ||
          !desktopWidth.matches
        ) {
          return;
        }

        const { gsap } = gsapModule;
        const { ScrollTrigger } = scrollTriggerModule;
        gsap.registerPlugin(ScrollTrigger);
        const lenis = new lenisModule.default({
          autoRaf: false,
          anchors: true,
          allowNestedScroll: true,
        });
        const updateScrollTriggers = () => ScrollTrigger.update();
        const removeScrollListener = lenis.on("scroll", updateScrollTriggers);
        const tick = (time: number) => lenis.raf(time * 1000);

        gsap.ticker.lagSmoothing(0);
        gsap.ticker.add(tick);
        destroyScroll = () => {
          gsap.ticker.remove(tick);
          removeScrollListener();
          lenis.destroy();
          gsap.ticker.lagSmoothing(500, 33);
        };
      } catch {
        // Smooth scrolling is an enhancement; native scrolling remains available.
      } finally {
        if (request === generation) loading = false;
      }
    }

    function syncSmoothScroll() {
      const shouldUseSmoothScroll =
        finePointer.matches && desktopWidth.matches && !reducedMotion.matches;
      if (!shouldUseSmoothScroll) {
        stopSmoothScroll();
        return;
      }
      void startSmoothScroll();
    }

    reducedMotion.addEventListener("change", syncSmoothScroll);
    finePointer.addEventListener("change", syncSmoothScroll);
    desktopWidth.addEventListener("change", syncSmoothScroll);
    syncSmoothScroll();

    return () => {
      active = false;
      reducedMotion.removeEventListener("change", syncSmoothScroll);
      finePointer.removeEventListener("change", syncSmoothScroll);
      desktopWidth.removeEventListener("change", syncSmoothScroll);
      stopSmoothScroll();
    };
  }, []);

  return children;
}
