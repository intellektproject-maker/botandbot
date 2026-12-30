// @vitest-environment jsdom
import { act, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { expect, test, vi } from "vitest";
import { AddressFields, blank } from "./address-form";

let answer: (r: unknown) => void = () => {};
vi.mock("@/lib/api", () => ({ api: () => new Promise((ok) => { answer = ok; }) }));
vi.mock("@/components/shop/provider", () => ({ useShop: () => ({ store: { states: [{ code: "33", name: "Tamil Nadu" }] } }) }));

function Form() {
  const [a, setA] = useState({ ...blank, city: "Chennai" });
  return <AddressFields value={a} onChange={setA} errorFor={() => null} />;
}

test("a key pressed in the moment when the state arrives does not wipe it", async () => {
  render(<Form />);
  fireEvent.change(screen.getByLabelText(/PIN code/), { target: { value: "600001" } });
  await act(async () => {
    answer({ states: ["Tamil Nadu"] });
    for (let i = 0; i < 5; i++) await Promise.resolve(); // the answer is handled, but the page is not drawn again yet
    fireEvent.change(screen.getByLabelText(/House, building/), { target: { value: "1 Test Street" } });
  });
  expect((screen.getByLabelText(/^State/) as HTMLSelectElement).value).toBe("33");
  expect((screen.getByLabelText(/House, building/) as HTMLInputElement).value).toBe("1 Test Street");
  expect((screen.getByLabelText(/PIN code/) as HTMLInputElement).value).toBe("600001");
});
