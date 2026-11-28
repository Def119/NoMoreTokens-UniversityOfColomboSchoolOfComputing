export type Work = {
  id: string;
  kind: "Product" | "Project";
  title: string;
  description: string;
};
export type Maker = {
  id: string;
  name: string;
  craft: string;
  bio: string;
  works: Work[];
};
export type Enquiry = {
  id: string;
  makerId: string;
  kind: string;
  idea: string;
  reference: string;
  sentAt: string;
  reply: string;
};
export type Market = { makers: Maker[]; enquiries: Enquiry[] };
export const seed: Market = {
  enquiries: [],
  makers: [
    { id: "forge", name: "Kelani Metal Studio", craft: "Metalwork", bio: "Custom mounts and display frames.", works: [
      {id:"frame",kind:"Project",title:"Steel display frame",description:"Welded steel supports for a freestanding exhibition piece."}] },
    { id: "cast", name: "Form Studio", craft: "Sculpture", bio: "Small decorative objects and commissioned figures.", works: [
      {id:"inlay",kind:"Project",title:"Translucent river inlay",description:"Cast pigmented epoxy resin into a carved channel for a commissioned sculpture."}] },    {
      id: "wood",
      name: "Kotte Wood Studio",
      craft: "Woodwork",
      bio: "Small timber displays and fitted shelving for shops and cafés.",
      works: [
        {
          id: "rail",
          kind: "Product",
          title: "Oak display rail",
          description: "A slim wooden rail with pegs for rotating prints.",
        },
        {
          id: "shelf",
          kind: "Project",
          title: "Café wall shelving",
          description: "Made-to-measure shelves for a narrow café wall.",
        },
      ],
    },
    {
      id: "paint",
      name: "Brush House",
      craft: "Painting",
      bio: "Hand-painted signs, illustrated panels and wall art.",
      works: [
        {
          id: "sign",
          kind: "Product",
          title: "Painted menu board",
          description: "Hand lettering and a painted finish on a wooden board.",
        },
        {
          id: "mural",
          kind: "Project",
          title: "Botanical wall mural",
          description: "A plant illustration scaled to a café entrance.",
        },
      ],
    },
    {
      id: "maker-x",
      name: "Loom Lane",
      craft: "Sewing",
      bio: "Cotton bags and aprons made in small batches.",
      works: [
        {
          id: "sample-x",
          kind: "Product",
          title: "Cotton tote bag",
          description: "Reinforced handles and plain cotton fabric.",
        },
        {
          id: "batch",
          kind: "Project",
          title: "Market tote batch",
          description: "A repeat run of cotton bags for a weekend market.",
        },
      ],
    },
  ],
};
export const key = "makewise.local-market.v1";
export function read(): Market {
  const saved = localStorage.getItem(key);
  if (!saved) return seed;
  const market: Market = JSON.parse(saved);
  return {...market, makers:[...market.makers, ...seed.makers.filter(m=>!market.makers.some(existing=>existing.id===m.id))]};
}
