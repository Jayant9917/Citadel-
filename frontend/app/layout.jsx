import "./globals.css";

export const metadata = {
  title: "AuthBridge",
};

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="bg-slate-100 text-slate-950 antialiased">{children}</body>
    </html>
  );
}
