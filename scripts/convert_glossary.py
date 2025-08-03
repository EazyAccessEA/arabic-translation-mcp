#!/usr/bin/env python3
"""
Convert the 150-term glossary to the format expected by the MCP glossary service
"""
import json
import requests

def convert_and_upload_glossary():
    # Read the 150-term glossary
    with open('/Users/abuaa/Desktop/arabic-translation-mcp/glossary_150.json', 'r', encoding='utf-8') as f:
        terms = json.load(f)
    
    print(f"Converting {len(terms)} terms...")
    
    # Convert to MCP format in batches
    batch_size = 20  # Upload in smaller batches
    batches = [terms[i:i + batch_size] for i in range(0, len(terms), batch_size)]
    
    total_uploaded = 0
    
    for batch_num, batch in enumerate(batches, 1):
        mcp_terms = []
        for term in batch:
            mcp_term = {
                "arabic": term["arabic"],
                "translation": term["translation"],
                "transliteration": term.get("transliteration", term["arabic"]),
                "category": term["category"],
                "preserve": True,  # Preserve all Islamic terms
                "context_sensitive": term["category"] in ["Fiqh", "Sharīʿah"],  # Legal terms are context sensitive
                "notes": f"From comprehensive Islamic glossary - {term['category']}"
            }
            
            # Add alternatives for common terms
            if any(word in term["translation"].lower() for word in ["prayer", "charity", "pilgrimage", "fasting"]):
                if "prayer" in term["translation"].lower():
                    mcp_term["alternatives"] = ["prayer", "ritual prayer"]
                elif "charity" in term["translation"].lower():
                    mcp_term["alternatives"] = ["charity", "alms"]
                elif "pilgrimage" in term["translation"].lower():
                    mcp_term["alternatives"] = ["pilgrimage"]
                elif "fasting" in term["translation"].lower():
                    mcp_term["alternatives"] = ["fasting"]
            
            mcp_terms.append(mcp_term)
        
        # Create update request
        update_request = {
            "updates": mcp_terms,
            "update_type": f"comprehensive_islamic_glossary_batch_{batch_num}",
            "scholar_approved": True
        }
        
        # Upload batch
        try:
            response = requests.post(
                "http://localhost:8007/glossary/update",
                json=update_request,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                batch_uploaded = result.get("terms_updated", 0)
                total_uploaded += batch_uploaded
                print(f"✅ Batch {batch_num}/{len(batches)}: Uploaded {batch_uploaded} terms")
            else:
                print(f"❌ Batch {batch_num} failed: {response.status_code} - {response.text}")
                
        except Exception as e:
            print(f"❌ Batch {batch_num} error: {e}")
    
    print(f"\n🎉 Upload complete! Total terms uploaded: {total_uploaded}")
    
    # Get final stats
    try:
        response = requests.get("http://localhost:8007/stats")
        if response.status_code == 200:
            stats = response.json()
            print(f"📊 Final glossary stats:")
            print(f"   Total terms: {stats['total_terms']}")
            print(f"   Categories: {len(stats['categories'])}")
            print(f"   Categories: {list(stats['categories'].keys())}")
    except Exception as e:
        print(f"Could not fetch final stats: {e}")

if __name__ == "__main__":
    convert_and_upload_glossary()