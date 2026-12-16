'use strict';
/* m2parse.js — the M2/SKIN geometry and BLP texture reads the avatar renderer
 * needs, reproduced here because the npm decoder they came from was deleted
 * when the BLP icon decoder moved to Rust.
 *
 * Two jobs, two decoders:
 *
 *   decodeBlp(path)  -> { width, height, rgba }
 *       BLP textures are decoded by the Rust `blp-decode` bin (data/blp-decode),
 *       the same decoder the icon pipeline uses. It writes a PNG; this file
 *       decodes that PNG back to RGBA, because the renderer needs the pixels in
 *       memory, not on disk. The bin is resolved FORGE-style:
 *       NOTTHOTT_BLP_DECODE > `blp-decode` on PATH.
 *
 *   loadModel(m2Path, skinPath) -> geometry
 *       The minimal M2 (MD21) + external .skin reads the renderer needs. These
 *       are reproduced byte-for-byte against what the old npm decoder returned:
 *       the same 48-byte vertex stride, the same texture component /
 *       material blend numbers, and the same batch normalization + shader
 *       filter that decides which skin batches survive. Only what the renderer
 *       reads is parsed; every other field is skipped.
 */

const fs = require('fs');
const os = require('os');
const path = require('path');
const zlib = require('zlib');
const { spawnSync } = require('child_process');

// ---- constants ----------------------------------------------------------

const BLP_DECODE = process.env.NOTTHOTT_BLP_DECODE || 'blp-decode';

// The legacy M2 header lives inside the MD21 chunk and every offset is relative
// to the chunk payload (not the file). Field offsets for the WotLK+ header that
// this renderer reads; arrays are {count:u32, offset:u32} pointers.
const MF = {
  name: 8, flags: 16, loops: 20, sequences: 28, sequenceIdxHashById: 36,
  bones: 44, boneIndicesById: 52, vertices: 60, skinProfileCount: 68,
  colors: 72, textures: 80, textureWeights: 88, textureTransforms: 96,
  textureIndicesById: 104, materials: 112, boneCombos: 120, textureCombos: 128,
  textureCoordCombos: 136, textureWeightCombos: 144, textureTransformCombos: 152,
  bounds: 160,
};

const VSTRIDE = 48; // pos(3f) boneWeights(4B) boneIndices(4B) normal(3f) uv(2f) uv2(2f)

const M2_MODEL_FLAG_USE_COMBINER_COMBOS = 8;

// The client's M2_MATERIAL_BLEND / M2_TEXTURE_COMBINER / M2_TEXTURE_COORD
// and shader enums, reproduced exactly (values, not names, matter to the
// renderer).
const BLEND = { OPAQUE: 0, ALPHA_KEY: 1, ALPHA: 2, NO_ALPHA_ADD: 3, ADD: 4, MOD: 5, MOD2X: 6 };
const COMBINER = { OPAQUE: 0, MOD: 1, DECAL: 2, ADD: 3, MOD2X: 4, FADE: 5, MOD2XNA: 6, ADDNA: 7 };
const COMBINER_OP_MASK = 0x7;
const COMBINER_ENV_MAP = 0x8;
const COMBINER_STAGE_SHIFT = 0x4;
const COORD = { ENV: 65535, T1: 0, T2: 1 };
const VSHADER = { T1: 0, T2: 1, ENV: 2, T1_T2: 3, T1_ENV: 4, ENV_T2: 5, ENV_ENV: 6, UNKNOWN: 7 };
const FSHADER = {
  OPAQUE: 0, MOD: 1, DECAL: 2, ADD: 3, MOD2X: 4, FADE: 5, OPAQUE_OPAQUE: 6,
  OPAQUE_ADD: 7, OPAQUE_ADDALPHA: 8, OPAQUE_ADDALPHA_ALPHA: 9, OPAQUE_MOD2X: 10,
  OPAQUE_MOD2XNA: 11, OPAQUE_MOD2XNA_ALPHA: 12, OPAQUE_ADDNA: 13, OPAQUE_MOD: 14,
  MOD_OPAQUE: 15, MOD_MOD: 16, MOD_ADD: 17, MOD_MOD2X: 18, MOD_MOD2XNA: 19,
  MOD_ADDNA: 20, ADD_MOD: 21, MOD2X_MOD2X: 22, UNKNOWN: 23,
};

// ---- PNG decode ---------------------------------------------------------

/* blp-decode writes an 8-bit RGBA PNG with a single IDAT and a filter-`none`
 * byte on every scanline. That shape is known, so reading it back is a fixed
 * inflate-and-strip, not a PNG decoder. */
function decodePng(bytes) {
  if (bytes.toString('latin1', 0, 8) !== '\x89PNG\r\n\x1a\n') {
    throw new Error('decoder produced a non-PNG');
  }
  let at = 8, width = 0, height = 0;
  const idat = [];
  while (at < bytes.length) {
    const len = bytes.readUInt32BE(at);
    const kind = bytes.toString('latin1', at + 4, at + 8);
    const data = bytes.subarray(at + 8, at + 8 + len);
    if (kind === 'IHDR') { width = data.readUInt32BE(0); height = data.readUInt32BE(4); }
    else if (kind === 'IDAT') idat.push(data);
    at += 12 + len;
  }
  if (!width || !height) throw new Error('decoder PNG has no IHDR');
  const raw = zlib.inflateSync(Buffer.concat(idat));
  const stride = width * 4;
  if (raw.length !== height * (stride + 1)) {
    throw new Error(`decoder PNG inflated to ${raw.length} bytes, expected ${height * (stride + 1)}`);
  }
  const rgba = Buffer.alloc(height * stride);
  for (let y = 0; y < height; y++) {
    raw.copy(rgba, y * stride, y * (stride + 1) + 1, (y + 1) * (stride + 1));
  }
  return { width, height, rgba };
}

/** A BLP -> {width, height, rgba} with the first mip only, via blp-decode. */
function decodeBlp(blpPath) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'blp-'));
  try {
    const manifest = path.join(dir, 'batch.json');
    const png = path.join(dir, 'out.png');
    fs.writeFileSync(manifest, JSON.stringify([{ blp: blpPath, png }]));
    const run = spawnSync(BLP_DECODE, ['--manifest', manifest], { encoding: 'utf8' });
    if (run.status !== 0) {
      throw new Error(`blp-decode failed for ${blpPath}: ${((run.stderr || '') + (run.stdout || '')).trim()}`);
    }
    if (!fs.existsSync(png)) throw new Error(`blp-decode produced no PNG for ${blpPath}`);
    return decodePng(fs.readFileSync(png));
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

// ---- M2 header / skin ---------------------------------------------------

function parseM2(bytes) {
  // bytes: the MD21 chunk payload (the legacy header lives inside it).
  if (bytes.toString('latin1', 0, 4) !== 'MD20' && bytes.toString('latin1', 0, 4) !== 'MD21') {
    // Older payloads keep the MD20 magic; either way the header below reads.
  }
  const rd = (off) => bytes.readUInt32LE(off);
  const flags = rd(MF.flags);

  const verticesPtr = { count: rd(MF.vertices), offset: rd(MF.vertices + 4) };
  const texturesPtr = { count: rd(MF.textures), offset: rd(MF.textures + 4) };
  const materialsPtr = { count: rd(MF.materials), offset: rd(MF.materials + 4) };
  const textureCombosPtr = { count: rd(MF.textureCombos), offset: rd(MF.textureCombos + 4) };
  const textureCoordCombosPtr = { count: rd(MF.textureCoordCombos), offset: rd(MF.textureCoordCombos + 4) };
  const textureWeightCombosPtr = { count: rd(MF.textureWeightCombos), offset: rd(MF.textureWeightCombos + 4) };
  const textureTransformCombosPtr = { count: rd(MF.textureTransformCombos), offset: rd(MF.textureTransformCombos + 4) };

  // vertices: raw interleaved 48-byte blocks (the renderer reinterprets them).
  const vertexBytes = bytes.subarray(verticesPtr.offset, verticesPtr.offset + verticesPtr.count * VSTRIDE);

  // textures: {component:u32, flags:u32, filename:{size,offset}} per record.
  const textures = [];
  for (let i = 0; i < texturesPtr.count; i++) {
    const base = texturesPtr.offset + i * 16;
    const component = rd(base);
    const tflags = rd(base + 4);
    const nameSize = rd(base + 8);
    const nameOffset = rd(base + 12);
    const filename = nameSize ? bytes.toString('utf8', nameOffset, nameOffset + nameSize - 1) : '';
    textures.push({ component, flags: tflags, filename });
  }

  // materials: {flags:u16, blendMode:u16} per record.
  const materials = [];
  for (let i = 0; i < materialsPtr.count; i++) {
    const base = materialsPtr.offset + i * 4;
    materials.push({ flags: bytes.readUInt16LE(base), blend: bytes.readUInt16LE(base + 2) });
  }

  const combos = (ptr) => {
    const out = [];
    for (let i = 0; i < ptr.count; i++) out.push(bytes.readUInt16LE(ptr.offset + i * 2));
    return out;
  };

  return {
    flags,
    vertices: vertexBytes,
    textures,
    materials,
    textureCombos: combos(textureCombosPtr),
    textureCoordCombos: combos(textureCoordCombosPtr),
    textureWeightCombos: combos(textureWeightCombosPtr),
    textureTransformCombos: combos(textureTransformCombosPtr),
  };
}

function parseSkin(bytes) {
  // m2skin: magic(4) then {count,offset} pointers for vertices(indices lookup),
  // indices(triangles), bones, skinSections, batches, then maxBoneCount.
  const rd = (off) => bytes.readUInt32LE(off);
  const offOf = (headerOff) => ({ count: rd(headerOff), offset: rd(headerOff + 4) });
  const skinVerticesPtr = offOf(4);    // the vertex lookup table
  const skinIndicesPtr = offOf(12);    // triangle indices
  const sectionsPtr = offOf(28);
  const batchesPtr = offOf(36);

  const vertices = [];
  for (let i = 0; i < skinVerticesPtr.count; i++) {
    vertices.push(bytes.readUInt16LE(skinVerticesPtr.offset + i * 2));
  }
  const indices = [];
  for (let i = 0; i < skinIndicesPtr.count; i++) {
    indices.push(bytes.readUInt16LE(skinIndicesPtr.offset + i * 2));
  }

  // skinSections: 48 bytes each; id, level, vertexStart/Count, indexStart/Count, ...
  const skinSections = [];
  for (let i = 0; i < sectionsPtr.count; i++) {
    const base = sectionsPtr.offset + i * 48;
    const id = bytes.readUInt16LE(base);
    const level = bytes.readUInt16LE(base + 2);
    skinSections.push({
      id,
      level,
      vertexStart: bytes.readUInt16LE(base + 4) | (level << 16),
      vertexCount: bytes.readUInt16LE(base + 6),
      indexStart: bytes.readUInt16LE(base + 8) | (level << 16),
      indexCount: bytes.readUInt16LE(base + 10),
    });
  }

  // batches: 24 bytes each.
  const batches = [];
  for (let i = 0; i < batchesPtr.count; i++) {
    const base = batchesPtr.offset + i * 24;
    batches.push({
      flags: bytes.readUInt8(base),
      priorityPlane: bytes.readInt8(base + 1),
      shaderId: bytes.readUInt16LE(base + 2),
      skinSectionIndex: bytes.readUInt16LE(base + 4),
      geosetIndex: bytes.readUInt16LE(base + 6),
      colorIndex: bytes.readUInt16LE(base + 8),
      materialIndex: bytes.readUInt16LE(base + 10),
      materialLayer: bytes.readUInt16LE(base + 12),
      textureCount: bytes.readUInt16LE(base + 14),
      textureComboIndex: bytes.readUInt16LE(base + 16),
      textureCoordComboIndex: bytes.readUInt16LE(base + 18),
      textureWeightComboIndex: bytes.readUInt16LE(base + 20),
      textureTransformComboIndex: bytes.readUInt16LE(base + 22),
    });
  }

  return { vertices, indices, skinSections, batches };
}

// ---- batch normalization + shader filter (ported from the former npm decoder) --

function substituteSimpleEffect(model, batches) {
  for (const batch of batches) {
    if (batch.shaderId & 0x8000) continue;
    const material = model.materials[batch.materialIndex];
    let shaderId = 0;
    const stages = [0, 0];
    // Combiner
    const textureCombiner = material.blend === BLEND.OPAQUE
      ? COMBINER.OPAQUE
      : COMBINER.MOD;
    stages[0] |= textureCombiner;
    // Coord
    const textureCoord = model.textureCoordCombos[batch.textureCoordComboIndex];
    if (textureCoord === COORD.ENV) stages[0] |= COMBINER_ENV_MAP;
    if (textureCoord === COORD.T2) shaderId |= 0x4000;
    batch.shaderId = shaderId | (stages[0] << COMBINER_STAGE_SHIFT);
  }
}

function resolveTextureCombos(model, batches) {
  for (const batch of batches) {
    const textureIndices = [];
    const textureTransformIndices = [];
    for (let stage = 0; stage < batch.textureCount; stage++) {
      textureIndices.push(model.textureCombos[batch.textureComboIndex + stage]);
      textureTransformIndices.push(model.textureTransformCombos[batch.textureTransformComboIndex + stage]);
    }
    batch.textureIndices = textureIndices;
    batch.textureTransformIndices = textureTransformIndices;
  }
}

function substituteSpecializedEffect(model, batches) {
  resolveTextureCombos(model, batches);
  if (batches.filter((b) => b.materialLayer > 0).length === 0) return;

  let sharedMaterials = false;
  let previousMaterialIndex = -1;
  let firstLayerBatch = null;
  let firstLayerMaterial = null;
  const substitutions = [0, 0];
  for (let i = 0; i < batches.length; i++) {
    const currentBatch = batches[i];
    const currentMaterial = model.materials[currentBatch.materialIndex];
    const currentTextureOpT2 = currentBatch.shaderId & COMBINER_OP_MASK;
    const currentMaterialIndex = currentBatch.materialIndex;
    if (currentMaterialIndex === previousMaterialIndex) { sharedMaterials = true; continue; }
    previousMaterialIndex = currentBatch.materialIndex;

    if (currentBatch.materialLayer === 0) {
      substitutions[0] = 0; substitutions[1] = 0;
      if (currentBatch.textureCount > 0 && currentMaterial.blend === BLEND.OPAQUE) {
        currentBatch.shaderId &= 0xff8f;
      }
      firstLayerBatch = currentBatch;
      firstLayerMaterial = model.materials[currentBatch.materialIndex];
    }

    if (substitutions[0] === 1) {
      const isAlphaBlend = currentMaterial.blend === BLEND.ALPHA || currentMaterial.blend === BLEND.ALPHA_KEY;
      const isSingleTexture = currentBatch.textureCount === 1;
      const isSharedLighting = ((currentMaterial.flags ^ firstLayerMaterial.flags) & 1) === 0;
      const isSharedTextures = currentBatch.textureComboIndex === firstLayerBatch.textureComboIndex;
      const isSharedWeights = model.textureWeightCombos[currentBatch.textureWeightComboIndex] ===
        model.textureWeightCombos[firstLayerBatch.textureWeightComboIndex];
      if (isAlphaBlend && isSingleTexture && isSharedLighting && isSharedTextures && isSharedWeights) {
        currentBatch.shaderId = 0x8000;
        firstLayerBatch.shaderId = 0x8001;
        substitutions[0] = 3;
        continue;
      }
      substitutions[0] = 0;
    }

    if (substitutions[0] === 0 || substitutions[0] === 1) {
      const isOpaqueBlend = currentMaterial.blend === BLEND.OPAQUE;
      const isDualTexture = currentBatch.textureCount === 2;
      const isTextureOpT2Mod2x = currentTextureOpT2 === COMBINER.MOD2X || currentTextureOpT2 === COMBINER.MOD2XNA;
      if (isOpaqueBlend && isDualTexture && isTextureOpT2Mod2x) {
        const textureCoordT1 = model.textureCoordCombos[currentBatch.textureCoordComboIndex];
        const textureCoordT2 = model.textureCoordCombos[currentBatch.textureCoordComboIndex + 1];
        if (textureCoordT1 === COORD.T1 && textureCoordT2 === COORD.ENV) substitutions[0] = 1;
      }
    }

    if (substitutions[1] === 1) {
      const isAddOrMod2xBlend = currentMaterial.blend === BLEND.ADD || currentMaterial.blend === BLEND.MOD2X;
      const isSingleTexture = currentBatch.textureCount === 1;
      const isTextureCoordT1Env = model.textureCoordCombos[currentBatch.textureCoordComboIndex] === COORD.ENV;
      const isSharedWeights = model.textureWeightCombos[currentBatch.textureWeightComboIndex] ===
        model.textureWeightCombos[firstLayerBatch.textureWeightComboIndex];
      if (isAddOrMod2xBlend && isSingleTexture && isTextureCoordT1Env && isSharedWeights) {
        currentBatch.shaderId = 0x8000;
        firstLayerBatch.shaderId = currentMaterial.blend === BLEND.ADD ? 0x8002 : 14;
        firstLayerBatch.textureCount = 2;
        firstLayerBatch.textureIndices = [firstLayerBatch.textureIndices[0], currentBatch.textureIndices[0]];
        firstLayerBatch.textureTransformIndices = [
          firstLayerBatch.textureTransformIndices[0], currentBatch.textureTransformIndices[0],
        ];
        substitutions[1] = 2;
        continue;
      }
      substitutions[1] = 0;
    } else if (substitutions[1] === 2) {
      const isAlphaBlend = currentMaterial.blend === BLEND.ALPHA || currentMaterial.blend === BLEND.ALPHA_KEY;
      const isSingleTexture = currentBatch.textureCount === 1;
      const isSharedLighting = ((currentMaterial.flags ^ firstLayerMaterial.flags) & 1) === 0;
      const isSharedTextures = currentBatch.textureComboIndex === firstLayerBatch.textureComboIndex;
      const isSharedWeights = model.textureWeightCombos[currentBatch.textureWeightComboIndex] ===
        model.textureWeightCombos[firstLayerBatch.textureWeightComboIndex];
      if (isAlphaBlend && isSingleTexture && isSharedLighting && isSharedTextures && isSharedWeights) {
        currentBatch.shaderId = 0x8000;
        firstLayerBatch.shaderId = firstLayerBatch.shaderId === 0x8002 ? 0x8003 : 0x8001;
        substitutions[1] = 3;
        continue;
      }
      substitutions[1] = 0;
    }

    if (currentMaterial.blend === BLEND.OPAQUE &&
        currentBatch.textureCount === 1 &&
        model.textureCoordCombos[currentBatch.textureCoordComboIndex] === COORD.T1) {
      substitutions[1] = 1;
    }
  }

  if (sharedMaterials) {
    let prev = -1;
    for (let i = 0; i < batches.length; i++) {
      const currentBatch = batches[i];
      const previousBatch = i > 0 ? batches[i - 1] : null;
      if (currentBatch.materialIndex === prev) {
        currentBatch.shaderId = previousBatch.shaderId;
        currentBatch.textureCount = previousBatch.textureCount;
        currentBatch.textureIndices = previousBatch.textureIndices;
        currentBatch.textureTransformIndices = previousBatch.textureTransformIndices;
      } else {
        prev = currentBatch.materialIndex;
      }
    }
  }
}

function getSimpleBatchShaders(shaderId, textureCount, firstTextureCoord) {
  const combiner = [
    (shaderId >> COMBINER_STAGE_SHIFT) & COMBINER_OP_MASK,
    (shaderId >> 0) & COMBINER_OP_MASK,
  ];
  const envmap = [
    (shaderId >> COMBINER_STAGE_SHIFT) & COMBINER_ENV_MAP,
    (shaderId >> 0) & COMBINER_ENV_MAP,
  ];
  let vertexShader = VSHADER.UNKNOWN;
  let fragmentShader = FSHADER.UNKNOWN;
  if (textureCount === 1) {
    if (envmap[0]) vertexShader = VSHADER.ENV;
    else if (firstTextureCoord === COORD.T1) vertexShader = VSHADER.T1;
    else vertexShader = VSHADER.T2;
    switch (combiner[0]) {
      case COMBINER.OPAQUE: fragmentShader = FSHADER.OPAQUE; break;
      case COMBINER.MOD: fragmentShader = FSHADER.MOD; break;
      case COMBINER.DECAL: fragmentShader = FSHADER.DECAL; break;
      case COMBINER.ADD: fragmentShader = FSHADER.ADD; break;
      case COMBINER.MOD2X: fragmentShader = FSHADER.MOD2X; break;
      case COMBINER.FADE: fragmentShader = FSHADER.FADE; break;
      default: fragmentShader = FSHADER.MOD; break;
    }
    return { vertexShader, fragmentShader };
  }
  // 2 textures
  if (envmap[0] && envmap[1]) vertexShader = VSHADER.ENV_ENV;
  else if (envmap[0]) vertexShader = VSHADER.ENV_T2;
  else if (envmap[1]) vertexShader = VSHADER.T1_ENV;
  else vertexShader = VSHADER.T1_T2;
  switch (combiner[0]) {
    case COMBINER.OPAQUE:
      switch (combiner[1]) {
        case COMBINER.OPAQUE: fragmentShader = FSHADER.OPAQUE_OPAQUE; break;
        case COMBINER.ADD: fragmentShader = FSHADER.OPAQUE_ADD; break;
        case COMBINER.MOD2X: fragmentShader = FSHADER.OPAQUE_MOD2X; break;
        case COMBINER.MOD2XNA: fragmentShader = FSHADER.OPAQUE_MOD2XNA; break;
        case COMBINER.ADDNA: fragmentShader = FSHADER.OPAQUE_ADDNA; break;
        default: fragmentShader = FSHADER.OPAQUE_MOD; break;
      }
      break;
    case COMBINER.MOD:
      switch (combiner[1]) {
        case COMBINER.OPAQUE: fragmentShader = FSHADER.MOD_OPAQUE; break;
        case COMBINER.MOD: fragmentShader = FSHADER.MOD_MOD; break;
        case COMBINER.ADD: fragmentShader = FSHADER.MOD_ADD; break;
        case COMBINER.MOD2X: fragmentShader = FSHADER.MOD_MOD2X; break;
        case COMBINER.MOD2XNA: fragmentShader = FSHADER.MOD_MOD2XNA; break;
        case COMBINER.ADDNA: fragmentShader = FSHADER.MOD_ADDNA; break;
        default: fragmentShader = FSHADER.MOD_MOD; break;
      }
      break;
    case COMBINER.ADD:
      switch (combiner[1]) {
        case COMBINER.MOD: fragmentShader = FSHADER.ADD_MOD; break;
        default: fragmentShader = FSHADER.UNKNOWN;
      }
      break;
    case COMBINER.MOD2X:
      switch (combiner[1]) {
        case COMBINER.MOD2X: fragmentShader = FSHADER.MOD2X_MOD2X; break;
        default: fragmentShader = FSHADER.UNKNOWN;
      }
      break;
  }
  return { vertexShader, fragmentShader };
}

function getBatchShaders(model, batch) {
  if (!(batch.shaderId & 0x8000)) {
    const firstTextureCoord = model.textureCoordCombos[batch.textureCoordComboIndex];
    const shaders = getSimpleBatchShaders(batch.shaderId, batch.textureCount, firstTextureCoord);
    if (shaders.vertexShader !== VSHADER.UNKNOWN && shaders.fragmentShader !== FSHADER.UNKNOWN) {
      return shaders;
    }
    return getSimpleBatchShaders(0x11, batch.textureCount, firstTextureCoord);
  }
  switch (batch.shaderId & 0x7fff) {
    case 0: return { vertexShader: VSHADER.UNKNOWN, fragmentShader: FSHADER.UNKNOWN };
    case 1: return { vertexShader: VSHADER.T1_ENV, fragmentShader: FSHADER.OPAQUE_MOD2XNA_ALPHA };
    case 2: return { vertexShader: VSHADER.T1_ENV, fragmentShader: FSHADER.OPAQUE_ADDALPHA };
    case 3: return { vertexShader: VSHADER.T1_ENV, fragmentShader: FSHADER.OPAQUE_ADDALPHA_ALPHA };
    default: return { vertexShader: VSHADER.UNKNOWN, fragmentShader: FSHADER.UNKNOWN };
  }
}

// ---- geometry loader ----------------------------------------------------

function txidOf(bytes, textureCount) {
  // The texture-file-ID chunk in the MD21 body, scanned for by tag (same as the
  // renderer used to). Returns fileDataIDs per texture slot.
  const tail = bytes.subarray(bytes.length - 4 * 1024 * 1024);
  const at = tail.indexOf('TXID');
  if (at < 0) return [];
  const declared = tail.readUInt32LE(at + 4);
  const fits = Math.floor((tail.length - (at + 8)) / 4);
  const n = Math.min(fits, declared, textureCount);
  const ids = [];
  for (let i = 0; i < n; i++) ids.push(tail.readUInt32LE(at + 8 + i * 4));
  return ids;
}

/** Load an M2 + external .skin into the geometry the renderer draws. */
function loadModel(m2Path, skinPath) {
  const bytes = fs.readFileSync(m2Path);
  if (bytes.toString('latin1', 0, 4) !== 'MD21') throw new Error('not an MD21 model');
  const len = bytes.readUInt32LE(4);
  const payload = bytes.subarray(8, 8 + len);

  const model = parseM2(payload);

  // Skin: lookup table + triangle indices + sections + batches, then the same
  // normalization + shader filter the former npm decoder applied.
  const skin = parseSkin(fs.readFileSync(skinPath));
  const rawBatches = skin.batches.map((b) => Object.assign({}, b));
  substituteSimpleEffect(model, rawBatches);
  substituteSpecializedEffect(model, rawBatches);

  const sections = skin.skinSections.map((s, index) => ({
    index, id: s.id, indexStart: s.indexStart, indexCount: s.indexCount,
  }));

  const normalizedBatches = [];
  for (const b of rawBatches) {
    const shaders = getBatchShaders(model, b);
    if (shaders.vertexShader === VSHADER.UNKNOWN || shaders.fragmentShader === FSHADER.UNKNOWN) continue;
    const skinSection = sections[b.skinSectionIndex];
    const material = model.materials[b.materialIndex];
    const textures = [];
    for (let i = 0; i < b.textureCount; i++) {
      const textureIndex = b.textureIndices[i];
      textures.push(model.textures[textureIndex]);
    }
    normalizedBatches.push({
      skinSection,
      layer: b.materialLayer,
      priorityPlane: b.priorityPlane,
      material,
      textures,
    });
  }

  // The renderer's own view: interleaved floats, per-slot texture components,
  // and the sections/batches it draws.
  const floats = new Float32Array(model.vertices.buffer, model.vertices.byteOffset,
    model.vertices.byteLength / 4);
  const count = model.vertices.byteLength / VSTRIDE;
  const pos = new Float32Array(count * 3);
  const nrm = new Float32Array(count * 3);
  const uv = new Float32Array(count * 2);
  for (let v = 0; v < count; v++) {
    const o = v * (VSTRIDE / 4);
    pos[v * 3] = floats[o];
    pos[v * 3 + 1] = floats[o + 1];
    pos[v * 3 + 2] = floats[o + 2];
    nrm[v * 3] = floats[o + 5];
    nrm[v * 3 + 1] = floats[o + 6];
    nrm[v * 3 + 2] = floats[o + 7];
    uv[v * 2] = floats[o + 8];
    uv[v * 2 + 1] = floats[o + 9];
  }

  const lookup = skin.vertices;
  const indices = skin.indices;
  const slots = model.textures.map((t) => t.component);

  const batches = new Map();
  for (const b of normalizedBatches) {
    const index = b.skinSection ? sections.indexOf(b.skinSection) : -1;
    if (index < 0) continue;
    if (!batches.has(index)) batches.set(index, []);
    batches.get(index).push({
      layer: b.layer,
      priorityPlane: b.priorityPlane,
      blend: b.material ? b.material.blend : 0,
      materialFlags: b.material ? b.material.flags : 0,
      slot: b.textures.length ? model.textures.indexOf(b.textures[0]) : -1,
      indexStart: b.skinSection.indexStart,
      indexCount: b.skinSection.indexCount,
    });
  }

  const textureCount = model.textures.length;
  return {
    pos, uv, nrm, count, lookup, indices, sections, batches, slots, textureCount,
    txids: txidOf(bytes, textureCount),
    skinSlot: slots.indexOf(1),
    hairSlot: slots.indexOf(6),
    eyeSlot: slots.indexOf(19),
  };
}

// ---- self-test ----------------------------------------------------------

/* Synthetic assets for the self-test: a two-triangle M2 + skin and a 4x4
 * uncompressed-BGRA BLP2. Hand-built so the parser and decoder can be exercised
 * in a bare checkout with no client assets and no committed Blizzard data. */

function buildSyntheticM2() {
  // Legacy header fields are byte offsets into the MD21 payload; the data
  // blocks live after the 160-byte header.
  const V = 160;                     // 3 vertices * 48 bytes
  const T = V + 3 * 48;              // 1 texture record (16 bytes)
  const M = T + 16;                  // 1 material (4 bytes)
  const TC = M + 4;                  // textureCombos: [0] (2 bytes)
  const TCC = TC + 2;                // textureCoordCombos: [0] (2 bytes)
  const payload = Buffer.alloc(TCC + 2);
  const w32 = (off, v) => payload.writeUInt32LE(v >>> 0, off);
  const w16 = (off, v) => payload.writeUInt16LE(v & 0xffff, off);
  const ptr = (off, count, offset) => { w32(off, count); w32(off + 4, offset); };
  const wf = (off, v) => payload.writeFloatLE(v, off);

  payload.write('MD20', 0, 'latin1');
  w32(4, 264);                       // version (WotLK)
  ptr(8, 0, 0);                      // name {size, offset}
  w32(16, 0);                        // flags
  ptr(20, 0, 0); ptr(28, 0, 0); ptr(36, 0, 0);   // loops, sequences, seqHash
  ptr(44, 0, 0); ptr(52, 0, 0);      // bones, boneIndicesById
  ptr(60, 3, V);                     // vertices
  w32(68, 1);                        // skinProfileCount
  ptr(72, 0, 0);                     // colors
  ptr(80, 1, T);                     // textures
  ptr(88, 0, 0); ptr(96, 0, 0); ptr(104, 0, 0);  // weights, transforms, texById
  ptr(112, 1, M);                    // materials
  ptr(120, 0, 0);                    // boneCombos
  ptr(128, 1, TC);                   // textureCombos
  ptr(136, 1, TCC);                  // textureCoordCombos
  ptr(144, 0, 0); ptr(152, 0, 0);    // weightCombos, transformCombos

  // Three vertices: pos + normal + uv (weights/indices/uv2 left zero).
  const vert = (x, y, u, v) => {
    const o = V + 0;
    // set per-vertex base separately below
    return [x, y, u, v];
  };
  const vs = [[0, 0, 0, 0], [1, 0, 1, 0], [0, 1, 0, 1]];
  for (let i = 0; i < 3; i++) {
    const b = V + i * 48;
    vert(vs[i][0], vs[i][1], vs[i][2], vs[i][3]);
    wf(b + 0, vs[i][0]); wf(b + 4, vs[i][1]); wf(b + 8, 0);         // pos xyz
    wf(b + 20, 0); wf(b + 24, 0); wf(b + 28, 1);                     // normal
    wf(b + 32, vs[i][2]); wf(b + 36, vs[i][3]);                      // uv
  }

  w32(T, 1); w32(T + 4, 0); w32(T + 8, 0); w32(T + 12, 0);          // texture comp=1
  w16(M, 0); w16(M + 2, 0);                                          // material opaque
  w16(TC, 0); w16(TCC, 0);                                           // combos -> texture 0, coord T1

  const file = Buffer.concat([Buffer.from('MD21', 'latin1'),
    (() => { const h = Buffer.alloc(4); h.writeUInt32LE(payload.length, 0); return h; })(),
    payload]);
  return file;
}

function buildSyntheticSkin() {
  // "SKIN" header {count,offset} pointers, data after the 48-byte header.
  const V = 48;             // lookup [0,1,2] (3 u16 = 6 bytes)
  const I = V + 6;          // indices [0,1,2] (6 bytes)
  const S = I + 6;          // 1 skin section (48 bytes)
  const B = S + 48;         // 1 batch (24 bytes)
  const buf = Buffer.alloc(B + 24);
  const w32 = (o, v) => buf.writeUInt32LE(v >>> 0, o);
  const w16 = (o, v) => buf.writeUInt16LE(v & 0xffff, o);
  const ptr = (o, c, off) => { w32(o, c); w32(o + 4, off); };
  buf.write('SKIN', 0, 'latin1');
  ptr(4, 3, V);             // lookup (the "vertices" of a skin)
  ptr(12, 3, I);            // triangle indices
  ptr(20, 0, 0);            // bones
  ptr(28, 1, S);            // skinSections
  ptr(36, 1, B);            // batches
  w32(44, 0);               // maxBoneCount
  w16(V, 0); w16(V + 2, 1); w16(V + 4, 2);    // lookup 0,1,2
  w16(I, 0); w16(I + 2, 1); w16(I + 4, 2);    // indices 0,1,2
  // skin section: id=1, level=0, vertexStart=0, vertexCount=3, indexStart=0, indexCount=3
  w16(S + 0, 1); w16(S + 2, 0);
  w16(S + 4, 0); w16(S + 6, 3);
  w16(S + 8, 0); w16(S + 10, 3);
  // batch: shaderId 0, skinSectionIndex 0, materialIndex 0, layer 0, textureCount 1
  w16(B + 2, 0);            // shaderId
  w16(B + 4, 0);            // skinSectionIndex
  w16(B + 10, 0);           // materialIndex
  w16(B + 12, 0);           // materialLayer
  w16(B + 14, 1);           // textureCount
  w16(B + 16, 0);           // textureComboIndex
  w16(B + 18, 0);           // textureCoordComboIndex
  return buf;
}

function buildSyntheticBlp() {
  // BLP2, uncompressed (Raw3) BGRA, 4x4, one mip: 148-byte header, a 1024-byte
  // (unused, direct-content) palette, then 4x4 BGRA.
  const w = 4, h = 4, HDR = 148, PAL = 1024;
  const header = Buffer.alloc(HDR);
  header.write('BLP2', 0, 'latin1');
  header.writeUInt32LE(1, 4);      // content = direct
  header[8] = 3;                   // compression = Raw3
  header[9] = 8;                   // alpha bits
  header[10] = 8;                  // alpha type = eight-bit
  header[11] = 1;                  // has mipmaps
  header.writeUInt32LE(w, 12);
  header.writeUInt32LE(h, 16);
  header.writeUInt32LE(HDR + PAL, 20);   // mip offset
  header.writeUInt32LE(w * h * 4, 20 + 64 + 0); // mip size (sizes offset = 84)
  const px = Buffer.alloc(w * h * 4);
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    const o = (y * w + x) * 4;
    px[o] = x * 50; px[o + 1] = y * 50; px[o + 2] = 100; px[o + 3] = 255; // B,G,R,A
  }
  return Buffer.concat([header, Buffer.alloc(PAL), px]);
}

function selfTest() {
  const failures = [];
  const check = (ok, what) => { if (!ok) failures.push(what); };

  // Geometry: the synthetic model parses to the expected structure and slots.
  const m2 = buildSyntheticM2();
  const skin = buildSyntheticSkin();
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'm2parse-'));
  let mesh;
  try {
    const m2Path = path.join(dir, 'm.m2');
    const skinPath = path.join(dir, 'm.skin');
    fs.writeFileSync(m2Path, m2);
    fs.writeFileSync(skinPath, skin);
    mesh = loadModel(m2Path, skinPath);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
  check(mesh.count === 3, `vertex count is ${mesh.count}, expected 3`);
  check(mesh.sections.length === 1, `section count is ${mesh.sections.length}`);
  check(mesh.sections[0].id === 1, `section id is ${mesh.sections[0].id}`);
  check(mesh.slots.length === 1 && mesh.slots[0] === 1, `slots ${mesh.slots}`);
  check(mesh.skinSlot === 0, `skinSlot ${mesh.skinSlot}`);
  check(mesh.batches.size === 1 && (mesh.batches.get(0) || []).length === 1,
    'one batch did not survive normalization');
  check(Math.abs(mesh.pos[0]) < 1e-6 && Math.abs(mesh.pos[1]) < 1e-6,
    'vertex 0 position wrong');
  check(Math.abs(mesh.nrm[2] - 1) < 1e-6, 'vertex normal wrong');

  // Decoder: the synthetic BLP decodes to known RGBA through the Rust bin.
  let img;
  const blpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'blp-self-'));
  try {
    const blpPath = path.join(blpDir, 't.blp');
    fs.writeFileSync(blpPath, buildSyntheticBlp());
    img = decodeBlp(blpPath);
  } finally {
    fs.rmSync(blpDir, { recursive: true, force: true });
  }
  check(img.width === 4 && img.height === 4, `blp size ${img.width}x${img.height}`);
  check(img.rgba[0] === 100 && img.rgba[1] === 0 && img.rgba[2] === 0 && img.rgba[3] === 255,
    `blp pixel 0 is ${[...img.rgba.subarray(0, 4)]}, expected [100,0,0,255]`);
  check(img.rgba[6] === 50, `blp pixel (1,0) blue is ${img.rgba[6]}, expected 50`);

  if (failures.length) {
    for (const f of failures) console.error(`  ${f}`);
    console.error(`FAIL self-test: ${failures.length} check(s)`);
    return 1;
  }
  console.log('PASS self-test: synthetic M2/skin geometry and BLP decode (via blp-decode) hold');
  return 0;
}

module.exports = { loadModel, decodeBlp, parseM2, parseSkin, decodePng };

if (require.main === module && process.argv.includes('--self-test')) {
  process.exit(selfTest());
}
