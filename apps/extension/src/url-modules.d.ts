/** Plasmo's `url:` import scheme, which copies an asset into the build and hands back its URL. */
declare module "url:*" {
  const url: string;
  export default url;
}
