import { describe, expect, it } from "vitest";
import {
  cosineSimilarity,
  documentText,
  DUPLICATE_THRESHOLD,
  findDuplicate,
  vectorize
} from "../src/lib/similarity";

describe("vectorize", () => {
  it("counts words case-insensitively and ignores punctuation", () => {
    const vector = vectorize("Context, context! HANDOFF.");
    expect(vector.get("context")).toBe(2);
    expect(vector.get("handoff")).toBe(1);
  });

  it("returns an empty vector for empty text", () => {
    expect(vectorize("").size).toBe(0);
  });
});

describe("cosineSimilarity", () => {
  it("scores identical text at 1", () => {
    const text = "browser agents keep shared context";
    expect(cosineSimilarity(vectorize(text), vectorize(text))).toBeCloseTo(1, 10);
  });

  it("scores disjoint vocabularies at 0", () => {
    expect(cosineSimilarity(vectorize("alpha beta"), vectorize("gamma delta"))).toBe(0);
  });

  it("scores partial overlap between 0 and 1", () => {
    const score = cosineSimilarity(vectorize("alpha beta gamma"), vectorize("alpha beta delta"));
    expect(score).toBeGreaterThan(0);
    expect(score).toBeLessThan(1);
  });

  it("returns 0 when either side is empty", () => {
    expect(cosineSimilarity(vectorize(""), vectorize("alpha"))).toBe(0);
  });
});

describe("findDuplicate", () => {
  const candidates = [
    {
      id: "ctx-1",
      title: "Browser Use competitor analysis",
      summary: "GitHub repository for the Browser Use agent framework."
    },
    {
      id: "ctx-2",
      title: "Stripe usage-based billing",
      summary: "Meter events aggregate into invoice line items."
    }
  ];

  it("flags a near-identical share above the backend threshold", () => {
    const match = findDuplicate(
      "Browser Use competitor analysis: GitHub repository for the Browser Use agent framework.",
      candidates
    );
    expect(match?.id).toBe("ctx-1");
    expect(match?.score).toBeGreaterThanOrEqual(DUPLICATE_THRESHOLD);
  });

  it("returns null for unrelated text", () => {
    expect(findDuplicate("Kubernetes ingress controller comparison", candidates)).toBeNull();
  });

  it("picks the highest scoring candidate", () => {
    const match = findDuplicate("Stripe usage-based billing meter events invoice line items", candidates);
    expect(match?.id).toBe("ctx-2");
  });

  it("respects a custom threshold", () => {
    const text = "browser agents context";
    expect(findDuplicate(text, candidates, 0.99)).toBeNull();
    expect(findDuplicate(text, candidates, 0.1)?.id).toBe("ctx-1");
  });

  it("builds the compared document from title and summary", () => {
    expect(documentText("Title", "Summary")).toBe("Title Summary");
  });
});
