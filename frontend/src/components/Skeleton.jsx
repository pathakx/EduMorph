export function SkeletonLine({ width = 'w-full', height = 'h-4' }) {
    return (
        <div className={`${width} ${height} bg-gradient-to-r from-gray-200 via-gray-100 to-gray-200 bg-[length:400%_100%] rounded animate-shimmer`} />
    );
}

export function SkeletonCard() {
    return (
        <div className="bg-white rounded-xl border border-gray-100 p-5 space-y-3">
            <SkeletonLine height="h-6" width="w-2/3" />
            <SkeletonLine height="h-4" />
            <SkeletonLine height="h-4" width="w-5/6" />
            <SkeletonLine height="h-4" width="w-4/6" />
        </div>
    );
}

export function SkeletonGrid({ count = 4 }) {
    return (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {Array.from({ length: count }).map((_, i) => <SkeletonCard key={i} />)}
        </div>
    );
}
