import { useEffect, useRef, useState } from 'react';
import * as d3 from 'd3';

export default function KnowledgeGraphViewer() {
    const svgRef = useRef(null);
    const [graphData, setGraphData] = useState(null);

    useEffect(() => {
        fetch('/api/multimodal/knowledge-graph')
            .then(r => r.json())
            .then(setGraphData)
            .catch(console.error);
    }, []);

    useEffect(() => {
        if (!graphData || !svgRef.current) return;
        const { nodes, links } = graphData;
        if (!nodes.length) return;

        const svg = d3.select(svgRef.current);
        const W = svgRef.current.clientWidth || 700;
        const H = 420;
        svg.selectAll("*").remove();
        svg.attr("viewBox", `0 0 ${W} ${H}`);

        const simulation = d3.forceSimulation(nodes)
            .force("link", d3.forceLink(links).id(d => d.id).distance(100))
            .force("charge", d3.forceManyBody().strength(-200))
            .force("center", d3.forceCenter(W / 2, H / 2));

        const link = svg.append("g").selectAll("line")
            .data(links).enter().append("line")
            .attr("stroke", "#c4b5fd").attr("stroke-width", 1.5);

        const node = svg.append("g").selectAll("circle")
            .data(nodes).enter().append("circle")
            .attr("r", 22).attr("fill", "#7c3aed").attr("stroke", "#fff").attr("stroke-width", 2)
            .call(d3.drag()
                .on("start", (e, d) => { if (!e.active) simulation.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
                .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
                .on("end", (e, d) => { if (!e.active) simulation.alphaTarget(0); d.fx = null; d.fy = null; })
            );

        const label = svg.append("g").selectAll("text")
            .data(nodes).enter().append("text")
            .text(d => d.label.length > 12 ? d.label.slice(0, 11) + "…" : d.label)
            .attr("font-size", 10).attr("fill", "#fff").attr("text-anchor", "middle")
            .attr("dominant-baseline", "middle").style("pointer-events", "none");

        simulation.on("tick", () => {
            link.attr("x1", d => d.source.x).attr("y1", d => d.source.y)
                .attr("x2", d => d.target.x).attr("y2", d => d.target.y);
            node.attr("cx", d => d.x).attr("cy", d => d.y);
            label.attr("x", d => d.x).attr("y", d => d.y);
        });
    }, [graphData]);

    return (
        <div className="bg-white rounded-xl border border-gray-200 p-5">
            <h3 className="font-bold text-gray-800 mb-2">🕸️ Knowledge Graph</h3>
            <p className="text-xs text-gray-400 mb-3">Drag nodes to explore concept relationships</p>
            {(!graphData || !graphData.nodes.length)
                ? <p className="text-gray-400 text-sm text-center py-8">Upload documents to build the knowledge graph.</p>
                : <svg ref={svgRef} className="w-full rounded-lg bg-gray-50" height="420" />
            }
        </div>
    );
}
