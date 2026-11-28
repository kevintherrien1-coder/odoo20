import { expect, test } from "@odoo/hoot";
import {
    applyMatte,
    computeInputSize,
    toInputTensor,
} from "@partner_image_editor/image_editor/background_remover";

function makeRedCanvas(width, height) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext("2d");
    context.fillStyle = "#ff0000";
    context.fillRect(0, 0, width, height);
    return canvas;
}

function pixel(canvas, x, y) {
    return [...canvas.getContext("2d").getImageData(x, y, 1, 1).data];
}

test("the model input has a 512px short side and multiple of 32 dimensions", () => {
    expect(computeInputSize(1000, 1000)).toEqual({ width: 512, height: 512 });
    // 4:3, en paysage et en portrait: 682.7 px arrondi au multiple de 32 le plus proche.
    expect(computeInputSize(1600, 1200)).toEqual({ width: 672, height: 512 });
    expect(computeInputSize(1200, 1600)).toEqual({ width: 512, height: 672 });
    // Les petites photos sont agrandies.
    expect(computeInputSize(100, 100)).toEqual({ width: 512, height: 512 });
});

test("the model input limits the long side of very wide photos", () => {
    expect(computeInputSize(4000, 1000)).toEqual({ width: 1024, height: 256 });
    // Jamais de dimension nulle.
    expect(computeInputSize(10000, 10)).toEqual({ width: 1024, height: 32 });
});

test("pixels become planar RGB values between -1 and 1", () => {
    const data = new Uint8ClampedArray([255, 0, 51, 255, 0, 255, 204, 255]);
    const tensor = toInputTensor({ data, width: 2, height: 1 });
    const expected = [1, -1, -1, 1, -0.6, 0.6];
    expect(tensor).toHaveLength(6);
    for (let i = 0; i < expected.length; i++) {
        expect(tensor[i]).toBeCloseTo(expected[i], { margin: 0.001 });
    }
});

test("the matte becomes the transparency of a copy of the photo", () => {
    const source = makeRedCanvas(3, 1);
    const result = applyMatte(source, {
        data: new Float32Array([0, 0.5, 1]),
        width: 3,
        height: 1,
    });
    expect(pixel(result, 0, 0)[3]).toBe(0);
    expect(pixel(result, 1, 0)[3]).toBeWithin(126, 129);
    expect(pixel(result, 2, 0)).toEqual([255, 0, 0, 255]);
    // La photo d'origine n'est pas modifiée.
    expect(pixel(source, 0, 0)).toEqual([255, 0, 0, 255]);
});

test("the matte is stretched to the size of the photo", () => {
    const result = applyMatte(makeRedCanvas(40, 20), {
        data: new Float32Array([0, 1]),
        width: 2,
        height: 1,
    });
    expect([result.width, result.height]).toEqual([40, 20]);
    expect(pixel(result, 0, 19)[3]).toBeLessThan(10);
    expect(pixel(result, 39, 19)[3]).toBeGreaterThan(245);
});

test("the transparency the photo already had is kept", () => {
    const source = makeRedCanvas(2, 1);
    source.getContext("2d").clearRect(0, 0, 1, 1);
    const result = applyMatte(source, { data: new Float32Array([1, 1]), width: 2, height: 1 });
    expect(pixel(result, 0, 0)[3]).toBe(0);
    expect(pixel(result, 1, 0)[3]).toBe(255);
});
