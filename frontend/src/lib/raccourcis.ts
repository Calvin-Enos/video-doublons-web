export type ActionRaccourci = "suivant" | "precedent" | "ranger" | "ignorer" | "lecture" | "aide" | { original: number };

export function actionDepuisTouche(touche: string): ActionRaccourci | null {
  if (touche === "j" || touche === "J") return "suivant";
  if (touche === "k" || touche === "K") return "precedent";
  if (touche === "r" || touche === "R") return "ranger";
  if (touche === "i" || touche === "I") return "ignorer";
  if (touche === " ") return "lecture";
  if (touche === "?") return "aide";
  if (/^[1-9]$/.test(touche)) return { original: Number(touche) };
  return null;
}
