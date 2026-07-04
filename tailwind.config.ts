import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ["Rajdhani", "sans-serif"],
        body: ["Space Grotesk", "sans-serif"],
      },
      colors: {
        abyss: "#050711",
        void: "#080b18",
        panel: "#0d1328",
        rune: "#8b5cf6",
        ether: "#38bdf8",
        volt: "#22d3ee",
        relic: "#f59e0b",
        danger: "#fb7185",
        success: "#34d399",
      },
      boxShadow: {
        neon: "0 0 32px rgba(56, 189, 248, 0.25)",
        rune: "0 0 28px rgba(139, 92, 246, 0.22)",
        insetGlow: "inset 0 1px 0 rgba(255, 255, 255, 0.12)",
      },
      animation: {
        "float-in": "floatIn 560ms cubic-bezier(0.16, 1, 0.3, 1) both",
        "pulse-border": "pulseBorder 2.6s ease-in-out infinite",
        "toast-in": "toastIn 420ms cubic-bezier(0.16, 1, 0.3, 1) both",
        shimmer: "shimmer 2.4s linear infinite",
      },
      keyframes: {
        floatIn: {
          "0%": { opacity: "0", transform: "translateY(18px) scale(0.98)" },
          "100%": { opacity: "1", transform: "translateY(0) scale(1)" },
        },
        pulseBorder: {
          "0%, 100%": { boxShadow: "0 0 18px rgba(56, 189, 248, 0.18)" },
          "50%": { boxShadow: "0 0 34px rgba(139, 92, 246, 0.34)" },
        },
        toastIn: {
          "0%": { opacity: "0", transform: "translateX(20px) scale(0.96)" },
          "100%": { opacity: "1", transform: "translateX(0) scale(1)" },
        },
        shimmer: {
          "0%": { transform: "translateX(-100%)" },
          "100%": { transform: "translateX(100%)" },
        },
      },
    },
  },
  plugins: [],
} satisfies Config;
