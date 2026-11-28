import { expect, test } from "@odoo/hoot";
import {
    composeBackground,
    effectiveBackground,
    getOutputMimetype,
} from "@partner_image_editor/image_editor/image_composer";

function makeCanvas(width, height, paint) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    paint?.(canvas.getContext("2d"));
    return canvas;
}

function pixel(canvas, x, y) {
    return [...canvas.getContext("2d").getImageData(x, y, 1, 1).data];
}

test("a color background fills the transparent pixels only", () => {
    // Pixel de gauche transparent, pixel de droite bleu opaque.
    const source = makeCanvas(2, 1, (ctx) => {
        ctx.fillStyle = "#0000ff";
        ctx.fillRect(1, 0, 1, 1);
    });
    const result = composeBackground(source, { type: "color", color: "#ff0000" });
    expect(pixel(result, 0, 0)).toEqual([255, 0, 0, 255]);
    expect(pixel(result, 1, 0)).toEqual([0, 0, 255, 255]);
});

test("no background returns the source canvas untouched", () => {
    const source = makeCanvas(2, 2);
    expect(composeBackground(source, { type: "none" })).toBe(source);
});

test("a vertical gradient goes from the first color (top) to the second (bottom)", () => {
    const source = makeCanvas(1, 11);
    const result = composeBackground(source, {
        type: "gradient",
        from: "#000000",
        to: "#ffffff",
        direction: "vertical",
    });
    expect(pixel(result, 0, 0)[0]).toBeLessThan(40);
    expect(pixel(result, 0, 10)[0]).toBeGreaterThan(215);
});

test("an image background covers the whole canvas, centered", () => {
    // Image 20x10: rouge à gauche, bleu à droite. Sur un canvas 20x20, "cover" l'agrandit
    // à 40x20 et la recentre: on garde la moitié de chaque couleur. On lit des pixels loin
    // de la frontière, que le lissage de l'agrandissement mélange.
    const image = makeCanvas(20, 10, (ctx) => {
        ctx.fillStyle = "#ff0000";
        ctx.fillRect(0, 0, 10, 10);
        ctx.fillStyle = "#0000ff";
        ctx.fillRect(10, 0, 10, 10);
    });
    const result = composeBackground(makeCanvas(20, 20), { type: "image", image });
    expect(pixel(result, 2, 10).slice(0, 3)).toEqual([255, 0, 0]);
    expect(pixel(result, 17, 10).slice(0, 3)).toEqual([0, 0, 255]);
    // Rempli jusqu'en bas: aucune bande vide.
    expect(pixel(result, 2, 19)[3]).toBe(255);
});

test("output format depends on the background and on the source transparency", () => {
    const none = { type: "none" };
    // Source sans alpha (JPEG): fond blanc, sortie JPEG.
    expect(effectiveBackground(none, false)).toEqual({ type: "color", color: "#ffffff" });
    expect(getOutputMimetype(effectiveBackground(none, false))).toBe("image/jpeg");
    // Source avec alpha (PNG): on garde la transparence, sortie PNG.
    expect(effectiveBackground(none, true)).toEqual(none);
    expect(getOutputMimetype(effectiveBackground(none, true))).toBe("image/png");
    // Un fond choisi donne toujours une image opaque.
    const color = { type: "color", color: "#123456" };
    expect(effectiveBackground(color, true)).toEqual(color);
    expect(getOutputMimetype(color)).toBe("image/jpeg");
});
