# AutoGraphAI
Automatic generation of Knowledge Systems from unstructured text to support both Agentic context compression and institutional knowledge capture/retrieval by Agents.

### 1. Purpose
To enable access to low cost, agentic intelligence by minimizing wasteful agentic loops that balloon latency and cloud costs. 

Agents provide their LLM's with novel context, information that is not captured in their model weights. That novel context is vast, but often lacks clear unambiguous meaning, contains governance gaps and can only provide sparse retrieval. Because of the ambiguity, lack of governance and sparsity, agents need to run recursive context/tool calls, or run in "thinking" mode in order to capture complete traversal of all relevant information from databases, or the internet to answer a prompt. Speed need not be sacrificed in order to run local Agentic workflows.

### 3. Benefits
Knowledge graphs ground LLMs through deterministic relationships between entities (nouns) and are derived directly from human verified knowledge rather than probablstic 
modeling. RAG chunks embed combined context from entire paragraphs, while node-edge chunks embed context more granularly at the N-gram token level. KG retrieval comes after 
multi-hop graph traversal which:

- greatly decreases the likelihood of hallucination
- enables multi-hop reasoning for improved zero shot inference
- represents context with minimal token redundancy
- is natively understood by LLMs

### 4. Automated Knowledge Graph Development
Knowledge graph generation has been a tedious manual/semi-manual process involving Named Entity and Relationship Resolution, Part of Speech designation, Entity De-duplicaiton and Ontology maintenance. Advancements in LLM and harness features/quality reduces the barrier to the establishment and maintenance of KGs. 

Here, I implement a pipeline for a knowledge system that takes inspiration from [Ontology Pipeline](https://www.ontologypipeline.com/) by Jessica Talisman.

1. **Controlled Vocabulary**: Create a dictionary of all relevant concepts in the organizational dataset, their aliases/ acronyms etc. 
2. **Metadata Standard**: Include a Metadata Standard that defines the Administrative, Descriptive and Structural information needed to provide the lineage and location of the concept in the corpus.
3. **Taxonomy**: Categorize the nouns, verbs and properties according to their meaning and within respective hierarchies.
4. **Thesaurus**: Tells which concepts are aliases and which are related/connected.
5. **Ontology**: Gather set of unique triplets within the KG and establish grounding rules. This is the riskiest task to automate and will be performed by 
human-agent teaming with the human-to-agent task ratio declining over development cycles.
(ex. Supreme Court of The United States -> Federal Judiciary -> Governmental Institution)
6. **Knowledge Graph**: Based on text structure and semantic reasoning, establish subject-predicate-object triplets and their text-derived properties.