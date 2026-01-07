import asyncio
import json
from src.tools.smart_cycle import execute_mega_cycle

async def main():
    result = await execute_mega_cycle(target='src', focus=['quality', 'style', 'test', 'git'])
    with open('mega_cycle_report.json', 'w', encoding='utf-8') as f:
        f.write(result)
    print("Report saved to mega_cycle_report.json")

if __name__ == "__main__":
    asyncio.run(main())
