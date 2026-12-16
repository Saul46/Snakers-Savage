// Reduce una foto en el navegador antes de subirla. Las cámaras de 48-50 MP dan JPEG de 6-12 MB,
// más que el límite de 5 MB de la API; el servidor de todos modos la deja en 800 px.

const LADO_MAXIMO = 1600;
const CALIDAD = 0.85;

/** Devuelve un JPEG de máximo 1600 px por lado. Si el navegador no puede leerla, devuelve el archivo tal cual. */
export async function reducirFoto(archivo: File): Promise<File> {
  let mapa: ImageBitmap;
  try {
    mapa = await createImageBitmap(archivo, { imageOrientation: "from-image" });
  } catch {
    return archivo; // el servidor dará el error en español
  }
  const escala = Math.min(1, LADO_MAXIMO / Math.max(mapa.width, mapa.height));
  const lienzo = document.createElement("canvas");
  lienzo.width = Math.round(mapa.width * escala);
  lienzo.height = Math.round(mapa.height * escala);
  lienzo.getContext("2d")?.drawImage(mapa, 0, 0, lienzo.width, lienzo.height);
  mapa.close();
  const blob = await new Promise<Blob | null>((resolver) => lienzo.toBlob(resolver, "image/jpeg", CALIDAD));
  if (!blob) return archivo;
  return new File([blob], archivo.name.replace(/\.\w+$/, "") + ".jpg", { type: "image/jpeg" });
}
