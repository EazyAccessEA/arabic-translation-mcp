 NEXT LOGICAL STEPS - SYNCHRONIZED TASK ANALYSIS

  Based on your roadmap and current system status, here's the logical order of tasks to complete Phase One properly:

  🚨 IMMEDIATE PRIORITY (Week 1-2)

  1. Fix OCR Service Context Processing ⭐ [BLOCKING ISSUE]
  - Problem: OCR contexts are being created but failing to process
  - Impact: Entire pipeline is blocked - no images can be OCR'd
  - Action: Debug OCR service /process endpoint and fix context handling

  2. Standardize MCP Context Packet Schemas ⭐
  - Problem: Each service has inconsistent context formats
  - Impact: Services can't reliably communicate
  - Action: Create unified ContextPacket schema in /mcp_core/schemas/

  🏗️ FOUNDATION COMPLETION (Week 2-3)

  3. Complete MCP Core Infrastructure
  - Auth System: Implement service-to-service authentication
  - Context Store: PostgreSQL integration for context persistence
  - Logging: Centralized logging across all MCP nodes

  4. Storage Integration
  - MinIO/S3: Store original files with MCP context references
  - Asset Management: Link file assets to context IDs

  📡 PIPELINE COMPLETION (Week 3-4)

  5. Build Missing Service Skeletons
  - Translation Service: MarianMT/NLLB MCP agent
  - Layout Service: Pandoc + Paged.js MCP agent
  - Review Service: Human-in-loop MCP agent

  6. Queue System Implementation
  - RabbitMQ + Celery: Async job processing
  - Scalability: Handle large documents via segmentation

  🎨 UI & TESTING (Week 4)

  7. Enhanced Dashboard
  - MCP Context Flow: Real-time pipeline visualization
  - Scholar Interface: Upload, review, approve workflow

  8. Testing Framework
  - Playwright: UI/UX visual testing (per CLAUDE.md)
  - Pytest: Backend service testing


⏺ 🌐 PHASE TWO IMPLEMENTATION - TRANSLATION INTELLIGENCE

  Let's proceed methodically through Phase Two requirements. Based on your roadmap, Phase Two focuses on:

  1. Translation Node (MCP Agent) - MarianMT/NLLB with context-aware glossary
  2. Glossary & Translation Memory Node - Live terminology enforcement
  3. Enhanced Translation Pipeline - Theological precision

⏺ Update Todos
  ⎿  ☐ Assess current translation service capabilities
     ☐ Implement MarianMT/NLLB model integration
     ☐ Enhance Islamic glossary enforcement
     ☐ Build dedicated glossary management service
     ☐ Implement translation memory database
     ☐ Add context-aware translation logic
     ☐ Test theological precision in translations
     ☐ Integrate with live UI updates

⏺ Step 1: Assess Current Translation Service

  Let me first examine what translation capabilities we already have:

⏺ Update Todos
  ⎿  ☐ Assess current translation service capabilities
     ☐ Implement MarianMT/NLLB model integration
     ☐ Enhance Islamic glossary enforcement
     ☐ Build dedicated glossary management service
     ☐ Implement translation memory database
     ☐ Add context-aware translation logic
     ☐ Test theological precision in translations
     ☐ Integrate with live UI updates

⏺ List(services/translate)
  ⎿  Listed 13 paths (ctrl+r to expand)

⏺ Good! We already have several translation components. Let me examine the current capabilities:

⏺ Read(services/translate/ai_translator.py)
  ⎿  Read 50 lines (ctrl+r to expand)

⏺ Read(services/translate/glossary_manager.py)
  ⎿  Read 50 lines (ctrl+r to expand)

⏺ Excellent! We have a solid foundation. Let me check what translation models are currently being used:

⏺ Bash(curl -X POST http://localhost:8004/translate -H "Content-Type: application/json" -d '{"text":"بسم الله الرحمن الرحيم","preserve_glossary":true}')
  ⎿  {                                      
       "translation_id": "trans_1754222358",
       "result": {
     … +18 lines (ctrl+r to expand)

⏺ Update Todos
  ⎿  ☒ Assess current translation service capabilities
     ☐ Implement MarianMT/NLLB model integration
     ☐ Enhance Islamic glossary enforcement
     ☐ Build dedicated glossary management service
     ☐ Implement translation memory database
     ☐ Add context-aware translation logic
     ☐ Test theological precision in translations
     ☐ Integrate with live UI updates

⏺ Perfect! Assessment complete. Current system has:
  - ✅ AI-powered translation (DeepSeek API)
  - ✅ Scholarly fallback translation
  - ✅ Islamic glossary loading
  - ✅ Theological precision (maintains "Allāh", "Qurʾān" etc.)
