import tempfile
from pyvis.network import Network

def generate_graph_html(edges: list[dict]) -> str:
    """
    Tạo nội dung HTML của đồ thị sử dụng Pyvis dựa trên danh sách edges.
    Edges format: [{"source_id": "...", "source_name": "...", "target_id": "...", "target_name": "...", "edge_type": "...", "edge_desc": "..."}, ...]
    """
    if not edges:
        return "<p>Không có đồ thị để hiển thị.</p>"
        
    net = Network(height="500px", width="100%", bgcolor="#222222", font_color="white", directed=True)
    
    # Configure physics for better layout and interaction
    net.set_options("""
    var options = {
      "nodes": {
        "borderWidthSelected": 2,
        "color": {
          "border": "rgba(43,124,233,1)",
          "background": "rgba(105,179,253,1)",
          "highlight": {
            "border": "rgba(43,124,233,1)",
            "background": "rgba(210,229,255,1)"
          },
          "hover": {
            "border": "rgba(43,124,233,1)",
            "background": "rgba(210,229,255,1)"
          }
        },
        "font": {
          "color": "#ffffff"
        },
        "shape": "dot",
        "size": 15
      },
      "edges": {
        "color": {
          "color": "rgba(168,168,168,0.7)",
          "highlight": "rgba(255,165,0,1)",
          "hover": "rgba(255,165,0,0.8)"
        },
        "font": {
          "color": "#ffffff",
          "size": 10,
          "align": "middle"
        },
        "smooth": {
          "type": "continuous"
        }
      },
      "physics": {
        "forceAtlas2Based": {
          "gravitationalConstant": -50,
          "centralGravity": 0.01,
          "springLength": 100,
          "springConstant": 0.08
        },
        "minVelocity": 0.75,
        "solver": "forceAtlas2Based"
      },
      "interaction": {
        "hover": true,
        "navigationButtons": true,
        "tooltipDelay": 200
      }
    }
    """)
    
    nodes_added = set()
    
    for edge in edges:
        source_id = edge.get("source_id")
        source_name = edge.get("source_name")
        target_id = edge.get("target_id")
        target_name = edge.get("target_name")
        edge_type = edge.get("edge_type")
        edge_desc = edge.get("edge_desc")
        
        if source_id not in nodes_added:
            net.add_node(source_id, label=source_name, title=source_name)
            nodes_added.add(source_id)
            
        if target_id not in nodes_added:
            # We can include target_desc in the tooltip (title) if available
            target_desc = edge.get("target_desc", "")
            title = f"{target_name}\n\n{target_desc}" if target_desc else target_name
            net.add_node(target_id, label=target_name, title=title)
            nodes_added.add(target_id)
            
        # Add edge
        net.add_edge(source_id, target_id, label=edge_type, title=edge_desc)
        
    # Generate HTML
    try:
        html = net.generate_html()
        return html
    except Exception as e:
        print(f"Error generating pyvis HTML: {e}")
        return "<p>Lỗi khi tạo đồ thị trực quan.</p>"
