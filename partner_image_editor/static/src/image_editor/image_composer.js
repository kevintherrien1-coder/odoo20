/**
 * Pose un fond derrière une photo. Fonctions pures (aucun état), pour pouvoir
 * les tester sans monter le dialogue.
 *
 * Un fond (`background`) est l'un de :
 *   { type: "none" }
 *   { type: "color", color: "#rrggbb" }
 *   { type: "gradient", from, to, direction: "vertical" | "horizontal" | "diagonal" }
 *   { type: "image", image: CanvasImageSource }
 */

/**
 * Sans fond choisi, une photo sans transparence (JPEG) reçoit un fond blanc:
 * le JPEG n'a pas de canal alpha, les zones vides deviendraient noires.
 *
 * @param {Object} background
 * @param {boolean} keepAlpha la photo d'origine peut contenir de la transparence
 * @returns {Object}
 */
export function effectiveBackground(background, keepAlpha) {
    if (background.type === "none" && !keepAlpha) {
        return { type: "color", color: "#ffffff" };
    }
    return background;
}

/**
 * @param {Object} background un fond déjà passé par `effectiveBackground`
 * @returns {"image/png"|"image/jpeg"}
 */
export function getOutputMimetype(background) {
    return background.type === "none" ? "image/png" : "image/jpeg";
}

function paintBackground(ctx, width, height, background) {
    switch (background.type) {
        case "color": {
            ctx.fillStyle = background.color;
            ctx.fillRect(0, 0, width, height);
            break;
        }
        case "gradient": {
            const end = {
                vertical: [0, height],
                horizontal: [width, 0],
                diagonal: [width, height],
            }[background.direction] || [0, height];
            const gradient = ctx.createLinearGradient(0, 0, end[0], end[1]);
            gradient.addColorStop(0, background.from);
            gradient.addColorStop(1, background.to);
            ctx.fillStyle = gradient;
            ctx.fillRect(0, 0, width, height);
            break;
        }
        case "image": {
            // Comme `background-size: cover`: l'image remplit tout, centrée, sans déformation.
            const { image } = background;
            const imageWidth = image.naturalWidth || image.width;
            const imageHeight = image.naturalHeight || image.height;
            const scale = Math.max(width / imageWidth, height / imageHeight);
            const drawWidth = imageWidth * scale;
            const drawHeight = imageHeight * scale;
            ctx.drawImage(
                image,
                (width - drawWidth) / 2,
                (height - drawHeight) / 2,
                drawWidth,
                drawHeight
            );
            break;
        }
    }
}

/**
 * @param {HTMLCanvasElement} source la photo recadrée (peut contenir de la transparence)
 * @param {Object} background
 * @returns {HTMLCanvasElement} `source` si aucun fond, sinon un nouveau canvas
 */
export function composeBackground(source, background) {
    if (background.type === "none") {
        return source;
    }
    const canvas = document.createElement("canvas");
    canvas.width = source.width;
    canvas.height = source.height;
    const ctx = canvas.getContext("2d");
    paintBackground(ctx, canvas.width, canvas.height, background);
    ctx.drawImage(source, 0, 0);
    return canvas;
}
