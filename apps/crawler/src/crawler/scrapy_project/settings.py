BOT_NAME = "medibridge_crawler"

SPIDER_MODULES = ["crawler.scrapy_project.spiders"]
NEWSPIDER_MODULE = "crawler.scrapy_project.spiders"

# ADR-0004: default False per-source override; legal_clearance_status == 'approved' is mandatory.
ROBOTSTXT_OBEY = False
CONCURRENT_REQUESTS = 4
CONCURRENT_REQUESTS_PER_DOMAIN = 1
DOWNLOAD_DELAY = 2.0
AUTOTHROTTLE_ENABLED = True
RETRY_TIMES = 2
TELNETCONSOLE_ENABLED = False

USER_AGENT = "MediBridgeAI-Crawler/1.0 (+mailto:ops@medibridge.lk)"

DOWNLOADER_MIDDLEWARES = {
    "crawler.middlewares.GlobalDomainDenylistMiddleware": 100,
}

ITEM_PIPELINES = {
    "crawler.pipelines.CrawlerWriterStagingPipeline": 300,
}

REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
FEED_EXPORT_ENCODING = "utf-8"
