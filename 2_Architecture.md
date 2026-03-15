# ComiCan: Architecture & Data Flow

This document details how ComiCan utilizes the **Microsoft Agent Framework (MAF)** to orchestrate specialized Azure OpenAI models.

## 🤖 Microsoft Agent Framework & Orchestrator

ComiCan replaces a monolithic LLM call with a multi-agent orchestration pipeline using the official `agent-framework` Python package.

1. **Client Factories (`agents/clients.py`)**: Centralizes authentication (Key or DefaultAzureCredential) and returns strongly-typed MAF clients:
   - `AzureOpenAIResponsesClient`: For stateful conversational agents with instructions (`StoryAgent`, `CharacterAgent`).
   - `AzureOpenAIChatClient`: For modality-specific endpoints like Audio and Embeddings.

2. **The Orchestrator (`agents/orchestrator.py`)**: 
   - Acts as the central nervous system. 
   - Accepts the user's prompt and UI feature flags.
   - Executes the pipeline sequentially: `Memory -> Story -> Character -> Image -> Audio -> Storage`.
   - Formats and bridges the outputs (e.g., passing the parsed JSON from the Story Agent directly to the Character Agent).

## High-Level Architecture

ComiCan replaces a monolithic LLM call with a multi-agent orchestration pipeline. The pipeline executes sequentially (or iteratively, depending on the framework graph) to ensure visual and narrative consistency.

```mermaid
graph TD
    %% Base Infrastructure
    UI["Gradio UI<br/>(app_comic.py)"] 
    Orch["MAF Orchestrator<br/>(agents/orchestrator.py)"]
    
    %% Azure Resources
    subgraph Azure ["Azure AI Cloud"]
        idx[("Azure AI Search<br/>comican-stories")]
        gpt52["gpt-5.4<br/>(Chat & Vision)"]
        gptimg["gpt-image-1.5<br/>(DALL-E 3)"]
        gptaud["gpt-audio-1.5<br/>(TTS & Speech)"]
        embed["text-embedding-3-large"]
    end
    
    %% Agents
    subgraph Agents ["Microsoft Agent Framework"]
        MA["Memory<br/>Agent"]
        SA["Story<br/>Agent"]
        CA["Character<br/>Agent"]
        IA["Image<br/>Agent"]
        AA["Audio<br/>Agent"]
    end
    
    %% Connections (Framework)
    UI -- "User Prompt & Style" --> Orch
    Orch --> MA
    Orch --> SA
    Orch --> CA
    Orch --> IA
    Orch --> AA
    
    %% Data Flow
    MA -- "Vector Search" --> embed
    embed --> idx
    idx -- "Relevant Lore" --> MA
    MA -- "Context String" --> SA
    
    SA -- "Prompt + Context" --> gpt52
    gpt52 -- "6-Panel JSON Script" --> SA
    SA -- "Script" --> CA
    
    CA -- "Script + Reasoning" --> gpt52
    gpt52 -- "Visual Profiles & Rules" --> CA
    CA -- "Profiles" --> IA
    
    IA -- "Scene + Profiles" --> gptimg
    gptimg -- "1024x1024 Panels" --> IA
    IA -- "Images" --> AA
    
    AA -- "Dialogue" --> gptaud
    gptaud -- "Audio MP3s" --> AA
    AA -- "Audio" --> Orch
    
    Orch -- "Final Assets" --> UI
    
    %% Local Processing
    UI -. "Assembly" .-> PIL["PIL Layout<br/>(comic_layout.py)"]
    PIL -. "PDF/Image Export" .-> Export["Export Service"]
```
![Architecture](image-1.png)
## Agent Roles & Modalities

1. **Memory Agent (`text-embedding-3-large` + Azure AI Search)**  
   - **Role:** Implements Retrieval-Augmented Generation (RAG).  
   - **Function:** Embeds incoming user prompts and queries a 3072-dimension HNSW vector index to fetch past story lore or recurring characters, ensuring cinematic continuity across independent runs.

2. **Story Agent (`gpt-5.4`)**  
   - **Role:** The creative writer.  
   - **Function:** Uses the `AzureOpenAIResponsesClient` to apply rigid JSON schema instructions. Transforms user prompts and memory context into a structured 6-panel script (scene description, dialogue, emotion).

3. **Character Agent (`gpt-5.4` Vision/Reasoning)**  
   - **Role:** The character designer.  
   - **Function:** Analyzes the JSON script and establishes consistent visual rules (clothing, hair, accessories) for exactly who appears in each panel, preventing the image generator from "forgetting" what a character looks like.

4. **Image Agent (`gpt-image-1.5`)**  
   - **Role:** The illustrator.  
   - **Function:** Integrates the visual rules and scene descriptions to generate cohesive 1024x1024 PNG panels. Features advanced face-preservation and consistent style rendering.

5. **Audio Agent (`gpt-audio-1.5`)**  
   - **Role:** The voicecast.  
   - **Function:** Utilizes the new `/chat/completions` audio modality to output expressive, non-robotic MP3 voice acting. Maps character traits to specific backend voices (alloy, nova, onyx) for dynamic dialogue.

## 🔄 Step-by-Step Pipeline Flow

When a user clicks **Generate** in the Gradio UI, the Orchestrator runs the following pipeline:

### 1. Context Retrieval (Memory Agent)
*If `ENABLE_MEMORY=true`:* The prompt is sent to `text-embedding-3-large`. The vector is used to query the `comican-stories` Azure AI Search index for semantically similar past stories to maintain narrative continuity (lore).

### 2. Script Generation (Story Agent)
The user's prompt (plus retrieved memory context) is sent to `gpt-5.4` using the MAF `.as_agent()` instructions. The model returns a strictly formatted JSON array containing exactly 6 panels, including scene descriptions and dialogue.

### 3. Visual Profiling (Character Agent)
*If `ENABLE_CHARACTER_CONSISTENCY=true`:* The JSON script is analyzed by a second `gpt-5.4` agent. It generates a visual rulebook (physical traits, clothing) for every character mentioned in the script.

### 4. Illustration (Image Agent)
*If `ENABLE_IMAGE_GEN=true`:* For each of the 6 panels, the Image Agent calls `gpt-image-1.5` asynchronously. It bridges the scene description from Step 2 with the visual rulebook from Step 3, ensuring that characters look exactly the same in Panel 6 as they do in Panel 1.

### 5. Voice Acting (Audio Agent)
*If `ENABLE_AUDIO=true`:* For each panel's dialogue, the Audio Agent selects a voice based on the speaking character's age/gender profiles (e.g., `nova` for young female, `onyx` for adult male). It generates MP3 voice lines via `gpt-audio-1.5`. Next, it scripts and records an Intro (title announcement) and Conclusion (outro).

### 6. Archival (Memory Agent)
*If `ENABLE_MEMORY=true`:* The final JSON story script, newly generated characters, and metadata are concatenated, embedded, and saved as a new document in the Azure AI Search vector index for future retrieval.

### 7. Assembly
A local Python process (`comic_layout.py`) downloads the 6 images, applies speech bubbles using Pillow (PIL), and stitches them into a 2148x3192 manga page. The UI surfaces the final images, script, and audio players to the user.
