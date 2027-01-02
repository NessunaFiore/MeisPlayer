// El identificador de la PC es base64: puede llevar «+» y «/».
const LINK = /^\/link\/((?:pair-[a-f0-9]{32})|(?:pc-[A-Za-z0-9+/_-]{8,64}))$/;

/** Nombre del canal de vinculación que pide la dirección, si es válida. */
export const channelOf = (pathname) => LINK.exec(pathname)?.[1];
