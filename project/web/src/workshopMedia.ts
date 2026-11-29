export type StudioMedia = {
  cover: string;
  hover: string;
  alt: string;
};

export type WorkMedia = {
  image: string;
  alt: string;
};

const img = (file: string) => `${import.meta.env.BASE_URL}images/${file}`;

export const HERO_MEDIA = {
  image: img("hero-atelier.png"),
  alt: "Colombo craft atelier workbench with timber, brass, and cotton textiles",
};

const MAKER_MEDIA: Record<string, StudioMedia> = {
  wood: {
    cover: img("wood-shelving.png"),
    hover: img("wood-stands.png"),
    alt: "Handcrafted oak wall shelving and wooden peg display rail",
  },
  "wood-display": {
    cover: img("wood-stands.png"),
    hover: img("wood-shelving.png"),
    alt: "Modular mahogany counter display stands and bakery risers",
  },
  paint: {
    cover: img("paint-mural.png"),
    hover: img("paint-tiles.png"),
    alt: "Hand-painted botanical wall mural and artisanal studio brushes",
  },
  "cafe-clay": {
    cover: img("paint-tiles.png"),
    hover: img("paint-mural.png"),
    alt: "Hand-painted glazed ceramic botanical café wall tiles",
  },
  "craft-gift": {
    cover: img("paint-giftbox.png"),
    hover: img("paint-mural.png"),
    alt: "Hand-painted wooden keepsake gift boxes on natural linen",
  },
  forge: {
    cover: img("metal-steel.png"),
    hover: img("metal-arch.png"),
    alt: "Sleek welded matte-black steel display frames in a fabrication studio",
  },
  "metal-ornament": {
    cover: img("metal-arch.png"),
    hover: img("metal-steel.png"),
    alt: "Custom welded architectural steel arch framing courtyard daylight",
  },
  "ornament-brass": {
    cover: img("metal-brass.png"),
    hover: img("metal-steel.png"),
    alt: "Hand-forged brushed brass medallions and commemorative ornaments",
  },
  cast: {
    cover: img("sculpt-resin.png"),
    hover: img("wood-shelving.png"),
    alt: "Translucent pigmented epoxy resin inlay in carved hardwood",
  },
  "maker-x": {
    cover: img("textile-tote.png"),
    hover: img("textile-apron.png"),
    alt: "Minimalist unbleached natural cotton tote bags on an oak bench",
  },
  "maker-y": {
    cover: img("textile-tote.png"),
    hover: img("textile-apron.png"),
    alt: "Batch-stitched plain cotton shopping bags ready for market runs",
  },
  "textile-apron": {
    cover: img("textile-apron.png"),
    hover: img("textile-tote.png"),
    alt: "Heavyweight double-stitched canvas barista aprons on brass pegs",
  },
  "textile-unconfirmed": {
    cover: img("textile-tote.png"),
    hover: img("textile-apron.png"),
    alt: "Unbleached cotton drawstring pouches and small-batch packaging",
  },
  "textile-linen": {
    cover: img("textile-tote.png"),
    hover: img("textile-apron.png"),
    alt: "Small-batch stitched cotton and linen market totes in sunlit studio",
  },
};

const WORK_MEDIA: Record<string, WorkMedia> = {
  rail: {
    image: img("wood-shelving.png"),
    alt: "Slim wooden oak display rail with pegs",
  },
  shelf: {
    image: img("wood-shelving.png"),
    alt: "Made-to-measure timber café wall shelving",
  },
  "timber-stand": {
    image: img("wood-stands.png"),
    alt: "Precision-cut mahogany display stands for counters",
  },
  sign: {
    image: img("paint-mural.png"),
    alt: "Hand-painted wooden menu board and studio brushwork",
  },
  mural: {
    image: img("paint-mural.png"),
    alt: "Botanical wall mural in muted terracotta and sage",
  },
  "clay-tiles": {
    image: img("paint-tiles.png"),
    alt: "Hand-painted ceramic café wall tiles",
  },
  "painted-gift": {
    image: img("paint-giftbox.png"),
    alt: "Hand-painted wooden keepsake gift boxes",
  },
  frame: {
    image: img("metal-steel.png"),
    alt: "Welded matte-black steel exhibition display frame",
  },
  "steel-arch": {
    image: img("metal-arch.png"),
    alt: "Welded steel architectural garden arch",
  },
  "brass-ornament": {
    image: img("metal-brass.png"),
    alt: "Hand-forged brushed brass event ornament",
  },
  inlay: {
    image: img("sculpt-resin.png"),
    alt: "Translucent pigmented epoxy resin river inlay",
  },
  "sample-x": {
    image: img("textile-tote.png"),
    alt: "Plain cotton tote bag with reinforced handles",
  },
  batch: {
    image: img("textile-tote.png"),
    alt: "Repeat sewn batch of cotton market totes",
  },
  "sample-y": {
    image: img("textile-tote.png"),
    alt: "Plain cotton shopping bags stacked cleanly",
  },
  "cotton-drawstring": {
    image: img("textile-tote.png"),
    alt: "Sewn unbleached cotton drawstring pouches",
  },
  "linen-tote": {
    image: img("textile-tote.png"),
    alt: "Small-batch stitched cotton market tote",
  },
  "apron-canvas": {
    image: img("textile-apron.png"),
    alt: "Double-stitched canvas barista apron",
  },
};

function fallbackByKeywords(hint: string, label: string): StudioMedia {
  const q = hint.toLowerCase();
  if (q.includes("wood") || q.includes("timber") || q.includes("mahogany") || q.includes("oak")) {
    return {
      cover: img("wood-shelving.png"),
      hover: img("wood-stands.png"),
      alt: `${label} woodwork craft`,
    };
  }
  if (q.includes("tile") || q.includes("ceramic") || q.includes("clay")) {
    return {
      cover: img("paint-tiles.png"),
      hover: img("paint-mural.png"),
      alt: `${label} ceramic and painted tile work`,
    };
  }
  if (q.includes("paint") || q.includes("mural") || q.includes("art") || q.includes("gift")) {
    return {
      cover: img("paint-mural.png"),
      hover: img("paint-giftbox.png"),
      alt: `${label} hand-painted craft`,
    };
  }
  if (q.includes("brass")) {
    return {
      cover: img("metal-brass.png"),
      hover: img("metal-steel.png"),
      alt: `${label} forged brass craft`,
    };
  }
  if (q.includes("metal") || q.includes("steel") || q.includes("arch") || q.includes("weld")) {
    return {
      cover: img("metal-steel.png"),
      hover: img("metal-arch.png"),
      alt: `${label} metalwork fabrication`,
    };
  }
  if (q.includes("sculpt") || q.includes("resin") || q.includes("epoxy") || q.includes("inlay")) {
    return {
      cover: img("sculpt-resin.png"),
      hover: img("wood-shelving.png"),
      alt: `${label} sculptural resin craft`,
    };
  }
  if (q.includes("apron") || q.includes("canvas")) {
    return {
      cover: img("textile-apron.png"),
      hover: img("textile-tote.png"),
      alt: `${label} canvas apron tailoring`,
    };
  }
  if (q.includes("sew") || q.includes("textile") || q.includes("cotton") || q.includes("linen") || q.includes("bag") || q.includes("tote")) {
    return {
      cover: img("textile-tote.png"),
      hover: img("textile-apron.png"),
      alt: `${label} textile and sewing craft`,
    };
  }
  return {
    cover: HERO_MEDIA.image,
    hover: img("wood-shelving.png"),
    alt: `${label} workshop studio`,
  };
}

/** Resolve primary + hover editorial images for a workshop profile. */
export function getMakerMedia(
  makerId: string,
  craft: string,
  displayName = "Workshop",
): StudioMedia {
  return MAKER_MEDIA[makerId] ?? fallbackByKeywords(`${craft} ${displayName}`, displayName);
}

/** Resolve an editorial showcase image for a specific portfolio product or project. */
export function getWorkMedia(
  workId: string,
  makerId: string,
  craft = "",
  title = "Portfolio work",
): WorkMedia {
  if (WORK_MEDIA[workId]) return WORK_MEDIA[workId];
  const makerMatch = MAKER_MEDIA[makerId];
  if (makerMatch && !title) {
    return { image: makerMatch.cover, alt: makerMatch.alt };
  }
  const kw = fallbackByKeywords(`${title} ${craft}`, title);
  if (kw.cover !== HERO_MEDIA.image) {
    return { image: kw.cover, alt: kw.alt };
  }
  if (makerMatch) {
    return { image: makerMatch.cover, alt: title };
  }
  return { image: HERO_MEDIA.image, alt: title };
}
