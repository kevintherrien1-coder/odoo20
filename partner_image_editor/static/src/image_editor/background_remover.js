/**
 * Découpe la personne d'une photo, dans le navigateur, avec le modèle de "matting"
 * MODNet exécuté par onnxruntime-web (tous deux dans `static/lib`).
 *
 * Le modèle retourne un masque (`matte`) de transparence partielle, une valeur entre
 * 0 (fond) et 1 (personne) par pixel: c'est ce qui garde les cheveux fins.
 */
import { loadJS } from "@web/core/assets";
import { Mutex } from "@web/core/utils/concurrency";

const LIB_PATH = "/partner_image_editor/static/lib";
const MODEL_PATH = `${LIB_PATH}/modnet/model.onnx`;
// Tailles d'entrée de MODNet: petit côté à 512 px, dimensions multiples de 32.
const SHORT_SIDE = 512;
const MAX_LONG_SIDE = 1024;
const SIZE_MULTIPLE = 32;

let sessionPromise = null;
// La session n'accepte pas deux calculs simultanés (ex.: dialogue fermé puis rouvert
// pendant un découpage): ils sont faits un à la fois.
const mutex = new Mutex();

/**
 * Taille de la photo donnée au modèle. Les proportions sont conservées à l'arrondi
 * près; le grand côté est limité pour que les panoramas restent rapides à calculer.
 *
 * @param {number} width
 * @param {number} height
 * @returns {{ width: number, height: number }}
 */
export function computeInputSize(width, height) {
    const scale = Math.min(
        SHORT_SIDE / Math.min(width, height),
        MAX_LONG_SIDE / Math.max(width, height)
    );
    const round = (size) =>
        Math.max(1, Math.round((size * scale) / SIZE_MULTIPLE)) * SIZE_MULTIPLE;
    return { width: round(width), height: round(height) };
}

/**
 * @param {ImageData} imageData pixels RGBA opaques
 * @returns {Float32Array} les canaux R, puis V, puis B (NCHW), entre -1 et 1
 */
export function toInputTensor({ data, width, height }) {
    const size = width * height;
    const tensor = new Float32Array(3 * size);
    for (let i = 0; i < size; i++) {
        for (let channel = 0; channel < 3; channel++) {
            tensor[channel * size + i] = data[i * 4 + channel] / 127.5 - 1;
        }
    }
    return tensor;
}

function makeCanvas(width, height) {
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    return canvas;
}

/**
 * @param {HTMLCanvasElement} source la photo
 * @param {{ data: Float32Array, width: number, height: number }} matte
 * @returns {HTMLCanvasElement} une copie de la photo, transparente là où le masque vaut 0.
 *  La transparence que la photo avait déjà est conservée.
 */
export function applyMatte(source, matte) {
    const maskCanvas = makeCanvas(matte.width, matte.height);
    const maskContext = maskCanvas.getContext("2d");
    const mask = maskContext.createImageData(matte.width, matte.height);
    for (let i = 0; i < matte.width * matte.height; i++) {
        // `ImageData` borne et arrondit lui-même les valeurs entre 0 et 255.
        mask.data[i * 4 + 3] = matte.data[i] * 255;
    }
    maskContext.putImageData(mask, 0, 0);

    const result = makeCanvas(source.width, source.height);
    const context = result.getContext("2d");
    context.drawImage(source, 0, 0);
    // Ne garde de la photo que ce que couvre le masque, agrandi à la taille de la photo.
    context.globalCompositeOperation = "destination-in";
    context.imageSmoothingQuality = "high";
    context.drawImage(maskCanvas, 0, 0, result.width, result.height);
    return result;
}

async function createSession() {
    await loadJS(`${LIB_PATH}/onnxruntime/ort.wasm.min.js`);
    const { ort } = window;
    ort.env.wasm.wasmPaths = `${window.location.origin}${LIB_PATH}/onnxruntime/`;
    // Plusieurs fils exigeraient les en-têtes COOP/COEP, qu'Odoo n'envoie pas.
    ort.env.wasm.numThreads = 1;
    // Calcul dans un Web Worker: l'interface ne gèle pas.
    ort.env.wasm.proxy = true;
    return ort.InferenceSession.create(`${window.location.origin}${MODEL_PATH}`);
}

/**
 * La librairie et le modèle ne sont téléchargés qu'au premier découpage.
 */
function getSession() {
    if (!sessionPromise) {
        sessionPromise = createSession().catch((error) => {
            // Pour pouvoir réessayer (ex.: réseau coupé pendant le téléchargement).
            sessionPromise = null;
            throw error;
        });
    }
    return sessionPromise;
}

/**
 * @param {HTMLCanvasElement} source la photo
 * @returns {Promise<HTMLCanvasElement>} la photo sans son arrière-plan
 */
export async function removeBackground(source) {
    const session = await getSession();
    const { width, height } = computeInputSize(source.width, source.height);
    const canvas = makeCanvas(width, height);
    const context = canvas.getContext("2d", { willReadFrequently: true });
    // Les zones transparentes seraient lues en noir par le modèle.
    context.fillStyle = "#ffffff";
    context.fillRect(0, 0, width, height);
    context.imageSmoothingQuality = "high";
    context.drawImage(source, 0, 0, width, height);

    const input = new window.ort.Tensor(
        "float32",
        toInputTensor(context.getImageData(0, 0, width, height)),
        [1, 3, height, width]
    );
    const outputs = await mutex.exec(() => session.run({ [session.inputNames[0]]: input }));
    const { data } = outputs[session.outputNames[0]];
    return applyMatte(source, { data, width, height });
}
