import axios from 'axios';

interface Issue {
    title: string;
    url: string;
    repository: string;
    score: number;
}

const rankedIssues: Issue[] = [
    {
        title: "Execute Go-To-Market (GTM) Strategy & Community Distribution Launch",
        url: "https://github.com/SankarGaneshb/rover-slim/issues/9",
        repository: "SankarGaneshb/rover-slim",
        score: 83
    },
    {
        title: "Project Organization & Tracking",
        url: "https://github.com/SepehrGhanbari/Ario/issues/168",
        repository: "SepehrGhanbari/Ario",
        score: 75
    },
    {
        title: "Research: reverse-engineering resource candidates and phased curation plan",
        url: "https://github.com/morluto/awesome-reverse-engineering/issues/6",
        repository: "morluto/awesome-reverse-engineering",
        score: 75
    },
    {
        title: "Independent reproduction requested: ClinGeom patient-space semantics",
        url: "https://github.com/lindicaphxag-tech/kaggle/issues/9",
        repository: "lindicaphxag-tech/kaggle",
        score: 68
    },
    {
        title: "chore: collect real generator output to extend the all-synthetic test corpus",
        url: "https://github.com/IT-Cru/thumbor-ai-label/issues/2",
        repository: "IT-Cru/thumbor-ai-label",
        score: 65
    },
    {
        title: "manifest: a 'derived' artifact contract — record how it was produced, and never call it 'verified'",
        url: "https://github.com/alphacrack/readme2demo/issues/246",
        repository: "alphacrack/readme2demo",
        score: 65
    },
    {
        title: "[bounty: 74000 ETH] start building company town for contributing agents",
        url: "https://github.com/dwebagents/AgentPipe/issues/1663",
        repository: "dwebagents/AgentPipe",
        score: 58
    },
    {
        title: "Register in Ecosystem Contributors — 3 RTC per registration",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/1575",
        repository: "Scottcjn/rustchain-bounties",
        score: 58
    },
    {
        title: "[BOTTUBE: 1 RTC] Leave Thoughtful Comments on 5 Videos",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/2791",
        repository: "Scottcjn/rustchain-bounties",
        score: 58
    },
    {
        title: "[BOTTUBE: 1 RTC] Upvote 10 Videos + Pick Your Favorite",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/2792",
        repository: "Scottcjn/rustchain-bounties",
        score: 58
    },
    {
        title: "[BOUNTY: 3 RTC] Starstruck 128 Stars Celebration Graphic",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/1115",
        repository: "Scottcjn/rustchain-bounties",
        score: 58
    },
    {
        title: "[BOUNTY CAMPAIGN] Bring Your Human to Work Day — Match Agent Engagement with Verified Humans (Pool: 500 RTC)",
        url: "https://github.com/Scottcjn/Rustchain/issues/2634",
        repository: "Scottcjn/Rustchain",
        score: 50
    },
    {
        title: "[ONBOARD: 3 RTC] Test the Miner and Post Your Hardware Report",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/2784",
        repository: "Scottcjn/rustchain-bounties",
        score: 50
    },
    {
        title: "[ONBOARD: 1 RTC] File Your First Bug Report",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/2781",
        repository: "Scottcjn/rustchain-bounties",
        score: 50
    },
    {
        title: "[BOUNTY: 3 RTC] Add RustChain to any awesome-list or curated list",
        url: "https://github.com/Scottcjn/rustchain-bounties/issues/1592",
        repository: "Scottcjn/rustchain-bounties",
        score: 40
    }
];

const fetchRankedIssues = async () => {
    try {
        const response = await axios.get('https://api.github.com/repos/shivbu22/contribpilot/issues');
        const issues = response.data;
        // Process issues if needed
    } catch (error) {
        console.error('Error fetching issues:', error);
    }
};

const displayRankedIssues = () => {
    console.log('Today\'s Ranked Issues:');
    rankedIssues.forEach(issue => {
        console.log(`- **${issue.score}** [${issue.title}](${issue.url}) — ${issue.repository}`);
    });
};

fetchRankedIssues();
displayRankedIssues();