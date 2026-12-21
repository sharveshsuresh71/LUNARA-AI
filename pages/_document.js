import { Html, Head, Main, NextScript } from "next/document";

// Font faces live here, not in globals.css: Next's CSS loader cannot resolve absolute /fonts URLs.
const fontFaces = `
@font-face{font-family:"Inter Tight";src:url(/fonts/InterTight-400.woff2) format("woff2");font-weight:400;font-display:swap}
@font-face{font-family:"Inter Tight";src:url(/fonts/InterTight-500.woff2) format("woff2");font-weight:500;font-display:swap}
@font-face{font-family:"Inter Tight";src:url(/fonts/InterTight-600.woff2) format("woff2");font-weight:600;font-display:swap}
@font-face{font-family:"Newsreader";src:url(/fonts/Newsreader-Variable.woff2) format("woff2");font-weight:200 800;font-display:swap}
`;

export default function Document() {
  return (
    <Html lang="en">
      <Head>
        <meta name="theme-color" content="#2b8bf2" />
        <link rel="preload" href="/fonts/InterTight-400.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <link rel="preload" href="/fonts/Newsreader-Variable.woff2" as="font" type="font/woff2" crossOrigin="anonymous" />
        <link rel="icon" href="/favicon.png" type="image/png" />
        <style dangerouslySetInnerHTML={{ __html: fontFaces }} />
      </Head>
      <body>
        <Main />
        <NextScript />
      </body>
    </Html>
  );
}
