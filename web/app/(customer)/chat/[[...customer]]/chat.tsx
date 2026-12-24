"use client";
// /chat/<customer>: the customer's page. screens/customer.js fills it, and it is not in React yet.
import { memo, useEffect } from "react";

export const Chat = memo(function Chat() {      // it is painted once: from then on, screens/customer.js changes it
  useEffect(() => { import("@/screens/customer.js"); }, []);
  return <>
    <header id="top" hidden>
      <h1><b id="company" /> <span id="assistant" /></h1>
      <div className="row"><button id="language" type="button" aria-haspopup="dialog" /><button id="person" type="button" /></div>
    </header>
    <main id="said" tabIndex={-1} />
    <footer id="foot" hidden>
      <form id="form"><label className="only-read" htmlFor="text" id="write" /><textarea id="text" rows={1} /><button id="send" className="main" /></form>
      <div className="row"><button id="theft" type="button" hidden /><button id="country" type="button" aria-haspopup="dialog" hidden /><p id="contract" className="note small" /><a id="enter" className="button" hidden /></div>
    </footer>
    <dialog id="choose" aria-labelledby="choose-title" />
    <p id="told" className="only-read" role="status" />
  </>;
});
