import type { components } from "./schema";

type S = components["schemas"];
export type TripRequirements = S["TripRequirements"];
/** Request body: server defaults fill omitted fields. */
export type TripRequirementsInput = Partial<TripRequirements>;
export type RequirementsState = S["RequirementsState"];
export type SearchSessionOut = S["SearchSessionOut"];
export type RunOut = S["RunOut"];
export type OptionOut = S["OptionOut"];
export type LegOut = S["LegOut"];
export type TransferOut = S["TransferOut"];
export type AlternativesOut = S["AlternativesOut"];
export type AlternativeGroup = S["AlternativeGroup"];
export type HandoffLinksOut = S["HandoffLinksOut"];
export type SegmentProgress = S["SegmentProgress"];
export type ProvenanceSetOut = S["ProvenanceSetOut"];
export type ProvenanceTagOut = S["ProvenanceTagOut"];
export type Money = S["Money"];
