from TikTokApi import TikTokApi
from dotenv import load_dotenv
import asyncio
import os

load_dotenv()
ms = os.getenv("MS_TOKEN") #TikTok MS_Token from cookies

async def trending_videos():
    async with TikTokApi() as api:
        await api.create_sessions(ms_tokens=[ms], num_sessions=1, sleep_after=3, browser=os.getenv("TIKTOK_BROWSER", "chromium"))
        async for video in api.trending.videos(count=30):
            print(video)
            print(video.as_dict)

if __name__ == "__main__":
    asyncio.run(trending_videos())