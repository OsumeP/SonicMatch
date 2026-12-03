import { describe, expect, it } from "vitest";
import { clipWindow, mixToMono } from "./clip";

describe("clipWindow", () => {
  it("toma 10 s del centro de una canción", () => {
    expect(clipWindow(240)).toEqual({ startS: 115, durationS: 10 });
  });
  it("usa el archivo completo si dura menos que el fragmento", () => {
    expect(clipWindow(6.5)).toEqual({ startS: 0, durationS: 6.5 });
    expect(clipWindow(10)).toEqual({ startS: 0, durationS: 10 });
  });
});

describe("mixToMono", () => {
  it("promedia los canales en el rango pedido", () => {
    const l = new Float32Array([1, 1, 1, 1]);
    const r = new Float32Array([0, 0.5, -1, 0]);
    expect(Array.from(mixToMono([l, r], 1, 3))).toEqual([0.75, 0]);
  });
  it("deja intacto un canal único", () => {
    expect(Array.from(mixToMono([new Float32Array([0.1, 0.2, 0.3])], 0, 3))).toEqual([
      Math.fround(0.1),
      Math.fround(0.2),
      Math.fround(0.3),
    ]);
  });
});
